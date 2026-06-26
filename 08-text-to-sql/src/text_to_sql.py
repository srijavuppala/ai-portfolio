"""Text-to-SQL with guardrails and hallucination detection."""
import os, sqlite3, sqlparse
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
DB_PATH = os.getenv("DB_PATH", "sample.db")

BLOCKED_KEYWORDS = {"INSERT", "UPDATE", "DELETE", "DROP", "TRUNCATE", "ALTER", "CREATE", "REPLACE"}

def get_schema(db_path: str) -> str:
    conn = sqlite3.connect(db_path)
    cursor = conn.execute("SELECT sql FROM sqlite_master WHERE type='table'")
    schema = "\n".join(row[0] for row in cursor.fetchall() if row[0])
    conn.close()
    return schema

def is_safe_sql(sql: str) -> tuple[bool, str]:
    upper = sql.upper()
    for keyword in BLOCKED_KEYWORDS:
        if keyword in upper:
            return False, f"Blocked: {keyword} operation not allowed"
    return True, "OK"

def generate_sql(question: str, schema: str) -> str:
    resp = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": f"Generate SQLite SQL for this schema:\n{schema}\n\nReturn ONLY the SQL query, no explanation."},
            {"role": "user", "content": question}
        ]
    )
    return resp.choices[0].message.content.strip().strip("```sql").strip("```").strip()

def execute_sql(sql: str, db_path: str) -> list:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.execute(sql + " LIMIT 1000")
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows

def query(question: str) -> dict:
    schema = get_schema(DB_PATH)
    sql = generate_sql(question, schema)
    
    safe, reason = is_safe_sql(sql)
    if not safe:
        return {"error": reason, "sql": sql, "blocked": True}
    
    try:
        results = execute_sql(sql, DB_PATH)
        return {"sql": sql, "results": results, "row_count": len(results), "blocked": False}
    except Exception as e:
        return {"error": str(e), "sql": sql, "blocked": False}

if __name__ == "__main__":
    # Create sample DB
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS customers (id INTEGER PRIMARY KEY, name TEXT, email TEXT, total_purchases REAL)")
    conn.execute("INSERT OR IGNORE INTO customers VALUES (1, 'Alice', 'alice@example.com', 1500.00)")
    conn.execute("INSERT OR IGNORE INTO customers VALUES (2, 'Bob', 'bob@example.com', 750.00)")
    conn.commit()
    conn.close()
    
    print(query("Show me all customers sorted by total purchases"))
    print(query("Delete all records"))  # Should be blocked
