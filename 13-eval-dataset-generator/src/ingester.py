"""Ingest production logs, apply PII redaction and sampling."""
import json, re, sqlite3
from pathlib import Path
from datetime import datetime

DB = Path(__file__).parent.parent / "eval_gen.db"

PII_PATTERNS = [
    (r'\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b', '[EMAIL]', re.IGNORECASE),
    (r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b', '[PHONE]', 0),
    (r'\b(?:4[0-9]{12}|5[1-5][0-9]{14})\b', '[CARD]', 0),
    (r'\b\d{3}-\d{2}-\d{4}\b', '[SSN]', 0),
]

def redact_pii(text: str) -> str:
    for pattern, replacement, flags in PII_PATTERNS:
        text = re.sub(pattern, replacement, text, flags=flags)
    return text

def init_db():
    c = sqlite3.connect(DB)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS raw_logs(
        id INTEGER PRIMARY KEY, ts TEXT, user_id TEXT, model TEXT,
        prompt TEXT, response TEXT, latency_ms REAL, feedback INT, error TEXT,
        ingested_at TEXT);
    CREATE TABLE IF NOT EXISTS eval_cases(
        id INTEGER PRIMARY KEY, source_log_id INT, prompt TEXT, expected_output TEXT,
        auto_label_confidence REAL, failure_type TEXT, status TEXT DEFAULT 'pending',
        created_at TEXT, human_reviewed INT DEFAULT 0);
    """)
    c.commit(); c.close()
init_db()

def ingest_file(path: str, sampling: str = "signal_boosted") -> int:
    logs = []
    with open(path) as f:
        for line in f:
            try: logs.append(json.loads(line.strip()))
            except: continue
    
    # Apply sampling
    if sampling == "signal_boosted":
        # Oversample failures and negative feedback
        sampled = [l for l in logs if l.get("feedback") == -1 or l.get("error")]
        others  = [l for l in logs if l not in sampled]
        import random; random.shuffle(others)
        sampled.extend(others[:max(1, len(others)//3)])
    else:
        sampled = logs
    
    c = sqlite3.connect(DB)
    count = 0
    for log in sampled:
        prompt   = redact_pii(log.get("prompt",""))
        response = redact_pii(log.get("response",""))
        if not prompt: continue
        c.execute("INSERT INTO raw_logs(ts,user_id,model,prompt,response,latency_ms,feedback,error,ingested_at) VALUES(?,?,?,?,?,?,?,?,datetime('now'))",
                  (log.get("ts"), log.get("user_id"), log.get("model"),
                   prompt, response, log.get("latency_ms"), log.get("feedback"), log.get("error")))
        count += 1
    c.commit(); c.close()
    print(f"Ingested {count}/{len(logs)} logs from {path}")
    return count
