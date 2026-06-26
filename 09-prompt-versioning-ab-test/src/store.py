"""Prompt version registry backed by SQLite."""
import sqlite3, yaml, json, hashlib
from pathlib import Path
from datetime import datetime

DB = Path(__file__).parent.parent / "prompts.db"

def init():
    c = sqlite3.connect(DB)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS versions(
        id TEXT PRIMARY KEY, name TEXT, version TEXT, template TEXT,
        description TEXT, created_at TEXT, is_active INT DEFAULT 0);
    CREATE TABLE IF NOT EXISTS experiments(
        id TEXT PRIMARY KEY, name TEXT, variants TEXT, weights TEXT,
        metric TEXT, min_samples INT, confidence_level REAL,
        status TEXT DEFAULT 'running', created_at TEXT, winner TEXT);
    CREATE TABLE IF NOT EXISTS observations(
        id INTEGER PRIMARY KEY, experiment_id TEXT, variant TEXT,
        prompt_name TEXT, input_hash TEXT, score REAL, latency_ms REAL, ts TEXT);
    """)
    c.commit(); c.close()
init()

def register_version(name: str, version: str, template: str, description: str = "") -> str:
    vid = hashlib.md5(f"{name}:{version}".encode()).hexdigest()[:8]
    c = sqlite3.connect(DB)
    c.execute("INSERT OR REPLACE INTO versions VALUES(?,?,?,?,?,?,0)",
              (vid, name, version, template, description, datetime.now().isoformat()))
    c.commit(); c.close()
    return vid

def set_active(name: str, version: str):
    c = sqlite3.connect(DB)
    c.execute("UPDATE versions SET is_active=0 WHERE name=?", (name,))
    c.execute("UPDATE versions SET is_active=1 WHERE name=? AND version=?", (name, version))
    c.commit(); c.close()

def get_active(name: str) -> dict | None:
    c = sqlite3.connect(DB)
    row = c.execute("SELECT * FROM versions WHERE name=? AND is_active=1", (name,)).fetchone()
    c.close()
    if not row: return None
    cols = ["id","name","version","template","description","created_at","is_active"]
    return dict(zip(cols, row))

def list_versions(name: str) -> list[dict]:
    c = sqlite3.connect(DB)
    rows = c.execute("SELECT * FROM versions WHERE name=? ORDER BY created_at DESC", (name,)).fetchall()
    c.close()
    cols = ["id","name","version","template","description","created_at","is_active"]
    return [dict(zip(cols, r)) for r in rows]
