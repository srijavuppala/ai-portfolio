"""Evaluation engine — runs golden dataset, scores, diffs, alerts."""
import os, json, asyncio, sqlite3
from datetime import datetime
from pathlib import Path
from classifier import classify_email
from judge import judge_batch
from report import save_report
from drift_detector import check_drift, print_trend
from dotenv import load_dotenv

load_dotenv()
DB = Path(__file__).parent.parent / "eval_results.db"

COST_PER_TOKEN = {"gpt-4o-mini": 0.15e-6, "gpt-4o": 5e-6}

def init_db():
    conn = sqlite3.connect(DB)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS runs (
        run_id TEXT PRIMARY KEY, prompt_version TEXT, model TEXT,
        timestamp TEXT, pass_rate REAL, total INTEGER, passed INTEGER,
        avg_latency_ms REAL, total_cost_usd REAL, avg_judge_score REAL
    );
    CREATE TABLE IF NOT EXISTS case_results (
        run_id TEXT, case_id TEXT, expected TEXT, actual TEXT,
        passed INTEGER, confidence REAL, latency_ms REAL,
        prompt_tokens INTEGER, completion_tokens INTEGER,
        judge_score INTEGER, judge_reasoning TEXT
    );
    """)
    # Migrate: add new columns if upgrading from older DB
    for migration in [
        "ALTER TABLE runs ADD COLUMN avg_judge_score REAL",
        "ALTER TABLE case_results ADD COLUMN judge_score INTEGER",
        "ALTER TABLE case_results ADD COLUMN judge_reasoning TEXT",
    ]:
        try:
            conn.execute(migration)
        except sqlite3.OperationalError:
            pass   # column already exists
    conn.commit(); conn.close()

def get_last_run(prompt_version: str) -> dict | None:
    conn = sqlite3.connect(DB)
    cur = conn.execute(
        "SELECT * FROM runs WHERE prompt_version=? ORDER BY timestamp DESC LIMIT 1",
        (prompt_version,)
    )
    row = cur.fetchone()
    if not row:
        conn.close(); return None
    cols = [d[0] for d in cur.description]
    run = dict(zip(cols, row))
    cur2 = conn.execute("SELECT * FROM case_results WHERE run_id=?", (run["run_id"],))
    cases = cur2.fetchall()
    case_cols = [d[0] for d in cur2.description]
    run["cases"] = [dict(zip(case_cols, c)) for c in cases]
    conn.close()
    return run

async def run_eval(dataset_path: str = None, prompt_version: str = "v1.0") -> dict:
    init_db()
    if dataset_path is None:
        dataset_path = Path(__file__).parent.parent / "golden_dataset.json"
    dataset = json.loads(Path(dataset_path).read_text())

    run_id = f"{prompt_version}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    model = os.getenv("EVAL_MODEL", "gpt-4o-mini")

    # Run all cases concurrently (batched to avoid rate limits)
    batch_size = 5
    all_results = []
    for i in range(0, len(dataset), batch_size):
        batch = dataset[i:i+batch_size]
        results = await asyncio.gather(*[classify_email(c["email"], prompt_version) for c in batch])
        all_results.extend(zip(batch, results))
        await asyncio.sleep(0.5)

    # Compute metrics
    passed = sum(1 for case, res in all_results if res.category == case["expected_category"])
    pass_rate = passed / len(all_results)
    avg_latency = sum(r.latency_ms for _, r in all_results) / len(all_results)
    total_tokens = sum(r.prompt_tokens + r.completion_tokens for _, r in all_results)
    cost = total_tokens * COST_PER_TOKEN.get(model, 0.15e-6)

    # LLM-as-judge scoring
    print("Running LLM-as-judge scoring...")
    judge_inputs = [
        {
            "email": case["email"],
            "expected": case["expected_category"],
            "predicted": res.category,
            "summary": res.summary,
        }
        for case, res in all_results
    ]
    judge_scores = await judge_batch(judge_inputs)
    avg_judge_score = sum(j.score for j in judge_scores) / len(judge_scores)

    # Persist
    conn = sqlite3.connect(DB)
    conn.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?)",
                 (run_id, prompt_version, model, datetime.now().isoformat(),
                  pass_rate, len(all_results), passed, avg_latency, cost, avg_judge_score))
    for (case, res), jscore in zip(all_results, judge_scores):
        passed_flag = 1 if res.category == case["expected_category"] else 0
        conn.execute("INSERT INTO case_results VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                     (run_id, case["id"], case["expected_category"], res.category,
                      passed_flag, res.confidence, res.latency_ms,
                      res.prompt_tokens, res.completion_tokens,
                      jscore.score, jscore.reasoning))
    conn.commit(); conn.close()

    # Diff against previous run
    prev = get_last_run(prompt_version)
    regressions, improvements = [], []
    if prev:
        prev_cases = {c["case_id"]: c for c in prev["cases"]}
        for case, res in all_results:
            cid = case["id"]
            if cid in prev_cases:
                was_passing = prev_cases[cid]["passed"]
                is_passing = res.category == case["expected_category"]
                if was_passing and not is_passing:
                    regressions.append(cid)
                elif not was_passing and is_passing:
                    improvements.append(cid)

    delta = (pass_rate - prev["pass_rate"]) if prev else 0
    status = "PASS" if not regressions else ("WARN" if abs(delta) < 0.08 else "FAIL")

    result = {
        "run_id": run_id, "prompt_version": prompt_version, "model": model,
        "pass_rate": pass_rate, "passed": passed, "total": len(all_results),
        "avg_latency_ms": avg_latency, "cost_usd": cost,
        "avg_judge_score": avg_judge_score,
        "delta": delta, "regressions": regressions, "improvements": improvements,
        "status": status,
        "cases": [
            {
                "id": c["id"], "expected": c["expected_category"], "actual": r.category,
                "passed": r.category == c["expected_category"],
                "judge_score": j.score, "judge_reasoning": j.reasoning,
                "confidence": r.confidence, "summary": r.summary,
            }
            for (c, r), j in zip(all_results, judge_scores)
        ]
    }
    print(f"\n{'='*50}")
    print(f"Run: {run_id} | Status: {status}")
    print(f"Pass rate: {pass_rate:.1%} ({passed}/{len(all_results)}) | Delta: {delta:+.1%}")
    print(f"Avg judge score: {avg_judge_score:.2f}/5.0")
    print(f"Regressions: {regressions or 'none'} | Improvements: {improvements or 'none'}")
    print(f"Avg latency: {avg_latency:.0f}ms | Cost: ${cost:.4f}")

    # Generate HTML report
    report_path = save_report(result)
    result["report_path"] = str(report_path)

    # Drift detection
    drift = check_drift(prompt_version)
    if drift:
        print(f"\n{'!'*50}")
        print(drift.message)
        result["drift_alert"] = {"level": drift.level, "message": drift.message}
    else:
        result["drift_alert"] = None

    # ASCII trend
    print()
    print_trend(prompt_version)

    return result

if __name__ == "__main__":
    import sys
    version = sys.argv[1] if len(sys.argv) > 1 else "v1.0"
    asyncio.run(run_eval(prompt_version=version))
