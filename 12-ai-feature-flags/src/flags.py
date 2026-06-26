"""AI feature flag engine with gradual rollout and quality monitoring."""
import hashlib, sqlite3, json, time
from pathlib import Path
from datetime import datetime

DB = Path(__file__).parent.parent / "flags.db"

def init():
    c = sqlite3.connect(DB)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS flags(
        key TEXT PRIMARY KEY, baseline_fn TEXT, experimental_fn TEXT,
        rollout_pct REAL DEFAULT 0, quality_threshold REAL DEFAULT 0.85,
        status TEXT DEFAULT 'active', created_at TEXT,
        paused_reason TEXT, shadow_mode INT DEFAULT 0);
    CREATE TABLE IF NOT EXISTS observations(
        id INTEGER PRIMARY KEY, ts TEXT, flag_key TEXT, variant TEXT,
        user_id TEXT, quality_score REAL, latency_ms REAL);
    CREATE TABLE IF NOT EXISTS rollout_events(
        id INTEGER PRIMARY KEY, ts TEXT, flag_key TEXT, event TEXT,
        from_pct REAL, to_pct REAL, reason TEXT);
    """)
    c.commit(); c.close()
init()

def create_flag(key: str, rollout_pct: float = 0, quality_threshold: float = 0.85, shadow: bool = False):
    c = sqlite3.connect(DB)
    c.execute("INSERT OR REPLACE INTO flags(key,rollout_pct,quality_threshold,created_at,status,shadow_mode) VALUES(?,?,?,?,?,?)",
              (key, rollout_pct, quality_threshold, datetime.now().isoformat(), "active", 1 if shadow else 0))
    c.commit(); c.close()
    return {"key": key, "rollout_pct": rollout_pct}

def evaluate(flag_key: str, user_id: str) -> str:
    """Returns 'experimental' or 'baseline' — consistent per user."""
    c = sqlite3.connect(DB)
    row = c.execute("SELECT rollout_pct, status, shadow_mode FROM flags WHERE key=?", (flag_key,)).fetchone()
    c.close()
    if not row or row[1] != "active": return "baseline"
    rollout_pct, status, shadow = row
    h = int(hashlib.md5(f"{flag_key}:{user_id}".encode()).hexdigest(), 16) % 100
    variant = "experimental" if h < rollout_pct else "baseline"
    return "experimental" if shadow else variant  # shadow: run experimental but return baseline result

def record(flag_key: str, variant: str, user_id: str, quality_score: float, latency_ms: float = 0):
    c = sqlite3.connect(DB)
    c.execute("INSERT INTO observations(ts,flag_key,variant,user_id,quality_score,latency_ms) VALUES(datetime('now'),?,?,?,?,?)",
              (flag_key, variant, user_id, quality_score, latency_ms))
    
    # Auto-check quality after every 10 observations
    n = c.execute("SELECT COUNT(*) FROM observations WHERE flag_key=? AND variant='experimental'", (flag_key,)).fetchone()[0]
    if n % 10 == 0 and n >= 20:
        exp_avg = c.execute("SELECT AVG(quality_score) FROM observations WHERE flag_key=? AND variant='experimental' ORDER BY id DESC LIMIT 20", (flag_key,)).fetchone()[0] or 0
        base_avg = c.execute("SELECT AVG(quality_score) FROM observations WHERE flag_key=? AND variant='baseline' ORDER BY id DESC LIMIT 20", (flag_key,)).fetchone()[0] or 1
        threshold = c.execute("SELECT quality_threshold FROM flags WHERE key=?", (flag_key,)).fetchone()[0]
        if exp_avg < threshold or exp_avg < base_avg * 0.9:
            c.execute("UPDATE flags SET status='paused', paused_reason=? WHERE key=?",
                      (f"Quality degradation: experimental={exp_avg:.3f} < threshold={threshold:.3f}", flag_key))
            c.execute("INSERT INTO rollout_events(ts,flag_key,event,from_pct,to_pct,reason) VALUES(datetime('now'),?,'rollback',?,0,?)",
                      (flag_key, c.execute("SELECT rollout_pct FROM flags WHERE key=?", (flag_key,)).fetchone()[0],
                       f"Auto-rollback: quality {exp_avg:.3f} < {threshold:.3f}"))
            print(f"🚨 AUTO-ROLLBACK: {flag_key} — quality degraded to {exp_avg:.3f}")
    c.commit(); c.close()

def update_rollout(flag_key: str, new_pct: float, reason: str = "manual"):
    c = sqlite3.connect(DB)
    old = c.execute("SELECT rollout_pct FROM flags WHERE key=?", (flag_key,)).fetchone()
    old_pct = old[0] if old else 0
    c.execute("UPDATE flags SET rollout_pct=?, status='active' WHERE key=?", (new_pct, flag_key))
    c.execute("INSERT INTO rollout_events(ts,flag_key,event,from_pct,to_pct,reason) VALUES(datetime('now'),?,'update',?,?,?)",
              (flag_key, old_pct, new_pct, reason))
    c.commit(); c.close()

def get_stats(flag_key: str) -> dict:
    c = sqlite3.connect(DB)
    flag = c.execute("SELECT * FROM flags WHERE key=?", (flag_key,)).fetchone()
    stats = c.execute("""SELECT variant, AVG(quality_score) as avg_q, COUNT(*) as n 
                         FROM observations WHERE flag_key=? GROUP BY variant""", (flag_key,)).fetchall()
    events = c.execute("SELECT * FROM rollout_events WHERE flag_key=? ORDER BY id DESC LIMIT 5", (flag_key,)).fetchall()
    c.close()
    return {
        "flag": {"key": flag[0], "rollout_pct": flag[3], "status": flag[5]} if flag else {},
        "quality": {r[0]: {"avg": round(r[1],4), "n": r[2]} for r in stats},
        "recent_events": [{"event": e[3], "from": e[4], "to": e[5], "reason": e[6]} for e in events]
    }
