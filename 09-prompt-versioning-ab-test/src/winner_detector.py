"""Auto-winner detection: checks all running experiments, declares winners, sends alerts."""
import sqlite3
import math
import json
import logging
import os
from datetime import datetime
from pathlib import Path

DB = Path(__file__).parent.parent / "prompts.db"
WINNER_LOG_DB = Path(__file__).parent.parent / "winner_log.db"

MIN_SAMPLE = int(os.getenv("MIN_SAMPLE", "100"))
CONFIDENCE = float(os.getenv("CONFIDENCE", "0.95"))
SLACK_WEBHOOK = os.getenv("SLACK_WEBHOOK_URL", "")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)


def _init_winner_log():
    conn = sqlite3.connect(WINNER_LOG_DB)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS winner_declarations (
            id          INTEGER PRIMARY KEY,
            experiment_id TEXT NOT NULL,
            experiment_name TEXT,
            winner      TEXT NOT NULL,
            loser       TEXT,
            z_score     REAL,
            p_value     REAL,
            winner_mean REAL,
            loser_mean  REAL,
            winner_n    INT,
            loser_n     INT,
            declared_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


_init_winner_log()


def _z_to_p(z: float) -> float:
    """Approximate two-tailed p-value from z-score."""
    return 2 * (1 - 0.5 * (1 + math.erf(z / math.sqrt(2))))


def _get_variant_stats(conn: sqlite3.Connection, experiment_id: str) -> dict:
    rows = conn.execute(
        "SELECT variant, AVG(score), COUNT(*), STDEV(score) FROM observations WHERE experiment_id=? GROUP BY variant",
        (experiment_id,),
    ).fetchall()
    # SQLite has no built-in STDEV; compute manually
    stats = {}
    for row in rows:
        stats[row[0]] = {"mean": row[1] or 0.0, "n": row[2]}
    # Compute std dev manually
    for variant, s in stats.items():
        scores = [
            r[0]
            for r in conn.execute(
                "SELECT score FROM observations WHERE experiment_id=? AND variant=?",
                (experiment_id, variant),
            ).fetchall()
        ]
        if len(scores) > 1:
            mean = sum(scores) / len(scores)
            s["std"] = math.sqrt(sum((x - mean) ** 2 for x in scores) / (len(scores) - 1))
        else:
            s["std"] = 0.0
    return stats


def _run_z_test(stats: dict) -> dict | None:
    """Two-proportion z-test on exactly two variants."""
    if len(stats) != 2:
        return None
    variants = list(stats.keys())
    a, b = stats[variants[0]], stats[variants[1]]
    total = a["n"] + b["n"]
    if total == 0:
        return None
    pooled_p = (a["mean"] * a["n"] + b["mean"] * b["n"]) / total
    se = math.sqrt(pooled_p * (1 - pooled_p) * (1 / a["n"] + 1 / b["n"]))
    z = abs(a["mean"] - b["mean"]) / se if se > 0 else 0.0
    p = _z_to_p(z)
    winner_idx = 0 if a["mean"] >= b["mean"] else 1
    loser_idx = 1 - winner_idx
    return {
        "z_score": round(z, 4),
        "p_value": round(p, 6),
        "significant": p < (1 - CONFIDENCE),
        "winner": variants[winner_idx],
        "loser": variants[loser_idx],
        "winner_mean": round(stats[variants[winner_idx]]["mean"], 4),
        "loser_mean": round(stats[variants[loser_idx]]["mean"], 4),
        "winner_n": stats[variants[winner_idx]]["n"],
        "loser_n": stats[variants[loser_idx]]["n"],
    }


def _pause_loser(conn: sqlite3.Connection, experiment_id: str, winner: str):
    conn.execute(
        "UPDATE experiments SET status='paused', winner=? WHERE id=?",
        (winner, experiment_id),
    )
    conn.commit()


def _log_declaration(experiment_id: str, experiment_name: str, result: dict):
    conn = sqlite3.connect(WINNER_LOG_DB)
    conn.execute(
        """
        INSERT INTO winner_declarations
            (experiment_id, experiment_name, winner, loser, z_score, p_value,
             winner_mean, loser_mean, winner_n, loser_n, declared_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            experiment_id,
            experiment_name,
            result["winner"],
            result["loser"],
            result["z_score"],
            result["p_value"],
            result["winner_mean"],
            result["loser_mean"],
            result["winner_n"],
            result["loser_n"],
            datetime.now().isoformat(),
        ),
    )
    conn.commit()
    conn.close()


def _send_slack_alert(experiment_name: str, result: dict):
    """POST a message to a Slack incoming webhook if configured."""
    if not SLACK_WEBHOOK:
        log.info("SLACK_WEBHOOK_URL not set — skipping Slack alert")
        return
    try:
        import urllib.request, urllib.parse
        msg = (
            f":trophy: *A/B Winner Declared* — `{experiment_name}`\n"
            f"Winner: `{result['winner']}` (score {result['winner_mean']}, n={result['winner_n']})\n"
            f"Loser: `{result['loser']}` (score {result['loser_mean']}, n={result['loser_n']})\n"
            f"z={result['z_score']}, p={result['p_value']}"
        )
        payload = json.dumps({"text": msg}).encode()
        req = urllib.request.Request(
            SLACK_WEBHOOK,
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=5)
        log.info("Slack alert sent for experiment %s", experiment_name)
    except Exception as exc:
        log.warning("Failed to send Slack alert: %s", exc)


def check_all_experiments(every_n: int = 1) -> list[dict]:
    """
    Check all running experiments for statistical significance.
    Call after every `every_n` observations (caller is responsible for counting).
    Returns list of declaration dicts for experiments that reached significance.
    """
    if not DB.exists():
        log.warning("Database not found at %s", DB)
        return []

    conn = sqlite3.connect(DB)
    experiments = conn.execute(
        "SELECT id, name, min_samples, confidence_level FROM experiments WHERE status='running'"
    ).fetchall()

    declared = []
    for exp_id, exp_name, min_samples, conf_level in experiments:
        effective_min = min_samples or MIN_SAMPLE
        stats = _get_variant_stats(conn, exp_id)

        # Check all variants have reached minimum sample size
        total_n = sum(s["n"] for s in stats.values())
        if total_n < effective_min:
            log.debug(
                "Experiment %s: only %d observations (need %d)", exp_name, total_n, effective_min
            )
            continue

        result = _run_z_test(stats)
        if result is None:
            continue

        if result["significant"]:
            log.info(
                "Experiment '%s' reached significance: winner=%s (z=%s, p=%s)",
                exp_name,
                result["winner"],
                result["z_score"],
                result["p_value"],
            )
            _pause_loser(conn, exp_id, result["winner"])
            _log_declaration(exp_id, exp_name, result)
            _send_slack_alert(exp_name, result)
            declared.append({"experiment_id": exp_id, "experiment_name": exp_name, **result})
        else:
            log.debug(
                "Experiment '%s': not yet significant (z=%s, p=%s)",
                exp_name,
                result["z_score"],
                result["p_value"],
            )

    conn.close()
    return declared


def get_declaration_history() -> list[dict]:
    """Return all past winner declarations from the log DB."""
    if not WINNER_LOG_DB.exists():
        return []
    conn = sqlite3.connect(WINNER_LOG_DB)
    rows = conn.execute(
        "SELECT * FROM winner_declarations ORDER BY declared_at DESC"
    ).fetchall()
    cols = [
        "id", "experiment_id", "experiment_name", "winner", "loser",
        "z_score", "p_value", "winner_mean", "loser_mean",
        "winner_n", "loser_n", "declared_at",
    ]
    conn.close()
    return [dict(zip(cols, r)) for r in rows]


if __name__ == "__main__":
    print("Checking all experiments for significance...")
    results = check_all_experiments()
    if results:
        for r in results:
            print(f"  Winner declared: {r['experiment_name']} → {r['winner']}")
    else:
        print("  No experiments reached significance yet.")
    print("\nDeclaration history:")
    for d in get_declaration_history():
        print(f"  [{d['declared_at'][:19]}] {d['experiment_name']}: {d['winner']}")
