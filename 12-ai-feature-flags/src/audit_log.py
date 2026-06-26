"""Audit trail for all feature flag changes."""
import sqlite3
from pathlib import Path
from datetime import datetime

DB = Path(__file__).parent.parent / "flags.db"

# event_type values: created, rollout_changed, paused, resumed, rolled_back, deleted
EVENT_TYPES = {"created", "rollout_changed", "paused", "resumed", "rolled_back", "deleted"}

def _init():
    c = sqlite3.connect(DB)
    c.execute("""
    CREATE TABLE IF NOT EXISTS flag_events(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL,
        flag_key TEXT NOT NULL,
        event_type TEXT NOT NULL,
        old_value TEXT,
        new_value TEXT,
        triggered_by TEXT DEFAULT 'system',
        reason TEXT
    )""")
    c.commit()
    c.close()

_init()


def log_event(
    flag_key: str,
    event_type: str,
    old_value=None,
    new_value=None,
    triggered_by: str = "system",
    reason: str = None,
) -> int:
    """Insert a new audit event. Returns the new row id."""
    if event_type not in EVENT_TYPES:
        raise ValueError(f"Unknown event_type '{event_type}'. Must be one of {EVENT_TYPES}")
    import json
    c = sqlite3.connect(DB)
    cur = c.execute(
        """INSERT INTO flag_events(ts, flag_key, event_type, old_value, new_value, triggered_by, reason)
           VALUES(datetime('now'), ?, ?, ?, ?, ?, ?)""",
        (
            flag_key,
            event_type,
            json.dumps(old_value) if old_value is not None else None,
            json.dumps(new_value) if new_value is not None else None,
            triggered_by,
            reason,
        ),
    )
    row_id = cur.lastrowid
    c.commit()
    c.close()
    return row_id


def get_flag_history(flag_key: str) -> list[dict]:
    """Full event timeline for a single flag, oldest first."""
    c = sqlite3.connect(DB)
    rows = c.execute(
        """SELECT id, ts, flag_key, event_type, old_value, new_value, triggered_by, reason
           FROM flag_events WHERE flag_key=? ORDER BY id ASC""",
        (flag_key,),
    ).fetchall()
    c.close()
    return [_row_to_dict(r) for r in rows]


def get_recent_events(n: int = 20) -> list[dict]:
    """Latest n events across all flags, newest first."""
    c = sqlite3.connect(DB)
    rows = c.execute(
        """SELECT id, ts, flag_key, event_type, old_value, new_value, triggered_by, reason
           FROM flag_events ORDER BY id DESC LIMIT ?""",
        (n,),
    ).fetchall()
    c.close()
    return [_row_to_dict(r) for r in rows]


def get_events_by_type(event_type: str, limit: int = 50) -> list[dict]:
    """Return events filtered by event_type."""
    c = sqlite3.connect(DB)
    rows = c.execute(
        """SELECT id, ts, flag_key, event_type, old_value, new_value, triggered_by, reason
           FROM flag_events WHERE event_type=? ORDER BY id DESC LIMIT ?""",
        (event_type, limit),
    ).fetchall()
    c.close()
    return [_row_to_dict(r) for r in rows]


def _row_to_dict(row: tuple) -> dict:
    import json
    id_, ts, flag_key, event_type, old_val, new_val, triggered_by, reason = row
    def _parse(v):
        if v is None:
            return None
        try:
            return json.loads(v)
        except Exception:
            return v
    return {
        "id": id_,
        "ts": ts,
        "flag_key": flag_key,
        "event_type": event_type,
        "old_value": _parse(old_val),
        "new_value": _parse(new_val),
        "triggered_by": triggered_by,
        "reason": reason,
    }


if __name__ == "__main__":
    # Quick smoke test
    log_event("test-flag", "created", new_value={"rollout_pct": 0}, triggered_by="cli", reason="Initial creation")
    log_event("test-flag", "rollout_changed", old_value=0, new_value=25, triggered_by="dashboard")
    log_event("test-flag", "rolled_back", old_value=25, new_value=0, triggered_by="system", reason="Quality degraded to 0.72")

    print("Flag history for 'test-flag':")
    for e in get_flag_history("test-flag"):
        print(f"  [{e['ts']}] {e['event_type']} | {e['old_value']} -> {e['new_value']} | {e['reason']}")

    print("\nRecent events (all flags):")
    for e in get_recent_events(5):
        print(f"  [{e['id']}] {e['flag_key']} — {e['event_type']}")
