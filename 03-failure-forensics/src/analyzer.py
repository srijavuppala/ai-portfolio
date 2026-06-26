"""Backward trace analyzer — finds root cause of failures."""
import os, sqlite3, json
from pathlib import Path
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
DB = Path(__file__).parent.parent / "traces.db"

FAILURE_TYPES = ["Extraction Hallucination","Misclassification","Propagation Error","Prompt Failure","Context Loss"]

def get_trace(trace_id: str) -> dict:
    c = sqlite3.connect(DB)
    trace = c.execute("SELECT * FROM traces WHERE trace_id=?", (trace_id,)).fetchone()
    spans = c.execute("SELECT * FROM spans WHERE trace_id=?", (trace_id,)).fetchall()
    c.close()
    if not trace: return {}
    cols_t = ["trace_id","status","timestamp","final_output"]
    cols_s = ["trace_id","name","input","output","prompt","latency_ms","confidence","error"]
    return {**dict(zip(cols_t, trace)), "spans": [dict(zip(cols_s, s)) for s in spans]}

def diagnose(trace_id: str) -> dict:
    trace = get_trace(trace_id)
    if not trace: return {"error": "trace not found"}
    spans = trace["spans"]

    # Walk backward, find first low-confidence span
    for span in reversed(spans):
        if span["confidence"] < 3:
            # Ask LLM to explain why this step failed
            prompt = f"""Analyze why this pipeline step produced a bad output.

Step: {span['name']}
Input: {span['input'][:500]}
Output: {span['output'][:500]}

Identify the failure type from: {', '.join(FAILURE_TYPES)}
Return JSON: {{"failure_type": "...", "explanation": "...", "evidence": "..."}}"""
            r = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role":"user","content":prompt}],
                response_format={"type":"json_object"},
            )
            diagnosis = json.loads(r.choices[0].message.content)
            return {
                "root_cause_step": span["name"],
                "confidence": span["confidence"],
                "failure_type": diagnosis.get("failure_type"),
                "explanation": diagnosis.get("explanation"),
                "evidence": diagnosis.get("evidence"),
                "trace_id": trace_id,
            }
    return {"root_cause_step": None, "explanation": "All steps appear healthy (confidence ≥ 3)"}
