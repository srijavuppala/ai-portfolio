"""Metrics collector — persists trace/span statistics to SQLite."""
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

DB = Path(__file__).parent.parent / "traces.db"

# ---------------------------------------------------------------------------
# Schema bootstrap
# ---------------------------------------------------------------------------

def _ensure_metrics_tables(conn: sqlite3.Connection) -> None:
    """Add metrics-specific tables if they don't exist yet."""
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS metric_traces(
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        trace_id  TEXT NOT NULL,
        timestamp TEXT NOT NULL,
        status    TEXT NOT NULL,
        total_ms  REAL NOT NULL
    );
    CREATE TABLE IF NOT EXISTS metric_spans(
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        trace_id    TEXT NOT NULL,
        step        TEXT NOT NULL,
        status      TEXT NOT NULL,
        duration_ms REAL NOT NULL,
        confidence  INTEGER NOT NULL,
        error_msg   TEXT DEFAULT ''
    );
    CREATE INDEX IF NOT EXISTS idx_mt_ts   ON metric_traces(timestamp);
    CREATE INDEX IF NOT EXISTS idx_ms_step ON metric_spans(step);
    """)
    conn.commit()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def record_trace(trace: Any) -> None:
    """
    Persist a Trace (from pipeline.py) to the metrics tables.

    Accepts any object that has:
      - trace_id: str
      - status: str
      - spans: list of Span objects with .name, .latency_ms, .confidence, .error
    """
    total_ms = sum(getattr(s, "latency_ms", 0) for s in trace.spans)

    conn = sqlite3.connect(DB)
    _ensure_metrics_tables(conn)

    conn.execute(
        "INSERT INTO metric_traces(trace_id, timestamp, status, total_ms) VALUES(?,?,?,?)",
        (trace.trace_id, datetime.utcnow().isoformat(), trace.status, total_ms),
    )
    for span in trace.spans:
        status = "ok" if getattr(span, "confidence", 3) >= 3 else (
            "warning" if getattr(span, "confidence", 3) == 2 else "failed"
        )
        conn.execute(
            "INSERT INTO metric_spans(trace_id, step, status, duration_ms, confidence, error_msg) "
            "VALUES(?,?,?,?,?,?)",
            (
                trace.trace_id,
                span.name,
                status,
                span.latency_ms,
                span.confidence,
                getattr(span, "error", "") or "",
            ),
        )
    conn.commit()
    conn.close()


def get_step_failure_rates(last_n: int = 100) -> dict[str, float]:
    """
    Return {step_name: failure_rate} computed over the last `last_n` traces.

    Failure rate = fraction of spans for that step where status == 'failed'.
    Returns an empty dict if no data exists yet.
    """
    conn = sqlite3.connect(DB)
    _ensure_metrics_tables(conn)

    # Get trace_ids for the last N traces by insertion order
    rows = conn.execute(
        "SELECT trace_id FROM metric_traces ORDER BY id DESC LIMIT ?", (last_n,)
    ).fetchall()
    conn.close()

    if not rows:
        return {}

    trace_ids = [r[0] for r in rows]
    placeholders = ",".join("?" * len(trace_ids))

    conn = sqlite3.connect(DB)
    spans = conn.execute(
        f"SELECT step, status FROM metric_spans WHERE trace_id IN ({placeholders})",
        trace_ids,
    ).fetchall()
    conn.close()

    from collections import defaultdict
    counts: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "failed": 0})
    for step, status in spans:
        counts[step]["total"] += 1
        if status == "failed":
            counts[step]["failed"] += 1

    return {
        step: round(v["failed"] / v["total"], 4) if v["total"] else 0.0
        for step, v in counts.items()
    }


def get_slowest_steps(n: int = 5) -> list[dict]:
    """
    Return the top-N slowest steps ranked by average duration_ms.

    Each entry: {"step": str, "avg_ms": float, "max_ms": float, "count": int}
    """
    conn = sqlite3.connect(DB)
    _ensure_metrics_tables(conn)
    rows = conn.execute(
        """
        SELECT step,
               ROUND(AVG(duration_ms), 2) AS avg_ms,
               ROUND(MAX(duration_ms), 2) AS max_ms,
               COUNT(*)                   AS cnt
        FROM   metric_spans
        GROUP  BY step
        ORDER  BY avg_ms DESC
        LIMIT  ?
        """,
        (n,),
    ).fetchall()
    conn.close()

    return [
        {"step": r[0], "avg_ms": r[1], "max_ms": r[2], "count": r[3]}
        for r in rows
    ]


def get_throughput_by_hour() -> list[dict]:
    """Return trace counts grouped by hour for trend charts."""
    conn = sqlite3.connect(DB)
    _ensure_metrics_tables(conn)
    rows = conn.execute(
        """
        SELECT SUBSTR(timestamp, 1, 13) AS hour,
               COUNT(*)                 AS total,
               SUM(CASE WHEN status='failure' THEN 1 ELSE 0 END) AS failures
        FROM   metric_traces
        GROUP  BY hour
        ORDER  BY hour
        """
    ).fetchall()
    conn.close()
    return [{"hour": r[0], "total": r[1], "failures": r[2]} for r in rows]
