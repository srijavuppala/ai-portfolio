"""Discover interesting interactions and auto-generate eval cases."""
import os, json, sqlite3
from pathlib import Path
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
DB = Path(__file__).parent.parent / "eval_gen.db"

FAILURE_SIGNALS = ["feedback = -1", "error IS NOT NULL", "latency_ms > 1000"]

def score_interestingness(log: dict) -> float:
    score = 0.5
    if log.get("feedback") == -1: score += 0.3
    if log.get("error"): score += 0.2
    if log.get("latency_ms", 0) > 1000: score += 0.1
    if len(log.get("prompt","")) > 200: score += 0.1
    return min(1.0, score)

def auto_label(prompt: str, actual_response: str) -> dict:
    """Use GPT-4o to generate expected output and assess quality."""
    r = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"user","content":f"""Evaluate this LLM interaction:

Prompt: {prompt}
Actual Response: {actual_response}

Return JSON:
{{
  "expected_output": "<what the ideal response should be>",
  "quality_score": <0.0-1.0>,
  "confidence": <0.0-1.0>,
  "failure_type": "<null|hallucination|incomplete|off_topic|format_error|refusal>",
  "should_add_to_eval": <true/false>
}}"""}],
        response_format={"type":"json_object"},
    )
    return json.loads(r.choices[0].message.content)

def discover(n_candidates: int = 20) -> int:
    c = sqlite3.connect(DB)
    logs = c.execute("""
        SELECT r.id, r.prompt, r.response, r.feedback, r.error, r.latency_ms
        FROM raw_logs r
        LEFT JOIN eval_cases e ON e.source_log_id = r.id
        WHERE e.id IS NULL
        ORDER BY ABS(COALESCE(r.feedback,-1)) DESC, r.id DESC
        LIMIT ?""", (n_candidates,)).fetchall()
    
    added = 0
    for log in logs:
        log_id, prompt, response, feedback, error, latency = log
        label = auto_label(prompt, response or "")
        if label.get("should_add_to_eval"):
            c.execute("""INSERT INTO eval_cases(source_log_id,prompt,expected_output,auto_label_confidence,failure_type,status,created_at)
                         VALUES(?,?,?,?,?,?,datetime('now'))""",
                      (log_id, prompt, label["expected_output"], label["confidence"],
                       label.get("failure_type"), "pending"))
            added += 1
    c.commit(); c.close()
    print(f"Added {added} new eval cases from {len(logs)} candidates")
    return added

if __name__ == "__main__":
    from ingester import ingest_file
    ingest_file("sample_logs/production.jsonl")
    discover(20)
    # Print results
    c = sqlite3.connect(DB)
    cases = c.execute("SELECT id,prompt,failure_type,auto_label_confidence FROM eval_cases").fetchall()
    c.close()
    for case in cases:
        print(f"[{case[0]}] [{case[2] or 'ok'}] conf={case[3]:.2f} | {case[1][:60]}")
