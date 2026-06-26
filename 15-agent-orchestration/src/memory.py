"""3-tier memory system: working (dict) + episodic (SQLite) + long-term (ChromaDB)."""
import sqlite3, json
from pathlib import Path
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
import os
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

DB = Path(__file__).parent.parent / "memory.db"

# Working memory: in-process dict keyed by task_id
_working: dict[str, dict] = {}

def init_db():
    c = sqlite3.connect(DB)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS episodic(
        id INTEGER PRIMARY KEY, ts TEXT, task_id TEXT,
        goal TEXT, plan TEXT, outcome TEXT, duration_s REAL);
    CREATE TABLE IF NOT EXISTS facts(
        id INTEGER PRIMARY KEY, ts TEXT, key TEXT, value TEXT, source TEXT);
    """)
    c.commit(); c.close()
init_db()

# Working memory
def working_set(task_id: str, key: str, value):
    if task_id not in _working: _working[task_id] = {}
    _working[task_id][key] = value

def working_get(task_id: str, key: str = None):
    mem = _working.get(task_id, {})
    return mem.get(key) if key else mem

def working_clear(task_id: str): _working.pop(task_id, None)

# Episodic memory
def save_episode(task_id: str, goal: str, plan: list, outcome: str, duration_s: float):
    c = sqlite3.connect(DB)
    c.execute("INSERT INTO episodic(ts,task_id,goal,plan,outcome,duration_s) VALUES(datetime('now'),?,?,?,?,?)",
              (task_id, goal, json.dumps(plan), outcome, duration_s))
    c.commit(); c.close()

def recall_episodes(query: str, limit: int = 3) -> list[dict]:
    c = sqlite3.connect(DB)
    rows = c.execute("SELECT goal, outcome, ts FROM episodic ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    c.close()
    return [{"goal": r[0], "outcome": r[1], "ts": r[2]} for r in rows]

# Long-term facts
def store_fact(key: str, value: str, source: str = "agent"):
    c = sqlite3.connect(DB)
    c.execute("INSERT INTO facts(ts,key,value,source) VALUES(datetime('now'),?,?,?)", (key, value, source))
    c.commit(); c.close()

def recall_facts(query: str) -> list[dict]:
    c = sqlite3.connect(DB)
    rows = c.execute("SELECT key, value FROM facts ORDER BY id DESC LIMIT 10").fetchall()
    c.close()
    return [{"key": r[0], "value": r[1]} for r in rows]
