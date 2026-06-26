"""SQL generation with validation and hallucination detection."""
import os, json, sqlite3
from pathlib import Path
from openai import OpenAI
from guardrails import validate_sql, add_limit
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
DB     = Path(__file__).parent.parent / "sample.db"

def get_schema() -> str:
    conn = sqlite3.connect(DB)
    rows = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND sql IS NOT NULL").fetchall()
    conn.close()
    return "\n\n".join(r[0] for r in rows)

def generate_sql(question: str, schema: str) -> str:
    r = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role":"system","content":f"Generate SQLite SQL for this schema:\n{schema}\nReturn ONLY the SQL, no explanation, no markdown."},
            {"role":"user","content":question}
        ],
        temperature=0,
    )
    sql = r.choices[0].message.content.strip()
    return sql.strip("```sql").strip("```").strip()

def back_translate(sql: str) -> str:
    """Ask LLM to explain what the SQL does in plain English."""
    r = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"user","content":f"In one sentence, what does this SQL query do?\n{sql}"}],
    )
    return r.choices[0].message.content.strip()

def confidence_score(question: str, sql: str, rows: list) -> float:
    """Simple confidence based on validation signals."""
    score = 1.0
    back = back_translate(sql)
    # Check semantic alignment between question and back-translation
    check = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"user","content":f"Does this SQL description match the original question? Answer only 'yes' or 'no'.\nQuestion: {question}\nSQL does: {back}"}],
    )
    if "no" in check.choices[0].message.content.lower():
        score -= 0.4
    if not rows:
        score -= 0.2
    return max(0.0, min(1.0, score))

def execute(question: str) -> dict:
    schema = get_schema()
    sql = generate_sql(question, schema)
    safe, reason = validate_sql(sql)
    if not safe:
        return {"blocked": True, "reason": reason, "sql": sql}

    sql_limited = add_limit(sql)
    try:
        conn = sqlite3.connect(DB)
        conn.row_factory = sqlite3.Row
        rows = [dict(r) for r in conn.execute(sql_limited).fetchall()]
        conn.close()
    except Exception as e:
        return {"error": str(e), "sql": sql, "blocked": False}

    conf = confidence_score(question, sql, rows)
    return {"sql": sql, "rows": rows[:50], "row_count": len(rows),
            "confidence": conf, "blocked": False}

if __name__ == "__main__":
    from db_setup import *  # ensure DB exists
    tests = [
        "Show me the top 3 customers by total purchases",
        "Which products are in the Electronics category?",
        "Delete all customers",  # should be blocked
        "How many orders were completed in January 2024?",
    ]
    for q in tests:
        r = execute(q)
        if r.get("blocked"): print(f"🚫 BLOCKED: {q}\n   → {r['reason']}")
        elif r.get("error"):  print(f"❌ ERROR: {q}\n   → {r['error']}")
        else: print(f"✅ [{r['confidence']:.0%}] {q}\n   SQL: {r['sql']}\n   Rows: {r['row_count']}")
        print()
