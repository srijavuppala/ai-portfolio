"""
Arbitration history store — persists every arbitration result to SQLite.

Schema
------
arbitrations(id, ts, question, output, verdict, final_score,
             accuracy_score, logic_score, completeness_score, consensus)
"""
import json
import sqlite3
from pathlib import Path
from typing import Any, Optional

DB = Path(__file__).parent.parent / "arbitrations.db"

# ---------------------------------------------------------------------------
# Schema bootstrap
# ---------------------------------------------------------------------------

def _ensure_history_table(conn: sqlite3.Connection) -> None:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS arb_history(
        id                INTEGER PRIMARY KEY AUTOINCREMENT,
        ts                TEXT    NOT NULL,
        question          TEXT    NOT NULL,
        output            TEXT    NOT NULL,
        verdict           TEXT    NOT NULL,
        final_score       REAL    NOT NULL,
        accuracy_score    REAL,
        logic_score       REAL,
        completeness_score REAL,
        consensus         INTEGER NOT NULL DEFAULT 0
    );
    CREATE INDEX IF NOT EXISTS idx_ah_ts ON arb_history(ts);
    """)
    conn.commit()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def save_arbitration(result: dict) -> int:
    """
    Persist an arbitration result dict (as returned by arbitrator.arbitrate)
    to the history table.

    Returns the inserted row id.
    """
    scores = result.get("scores", {})
    # Consensus = True when all critics agree within 1 point of each other
    score_vals = list(scores.values())
    consensus = int(
        len(score_vals) >= 2
        and (max(score_vals) - min(score_vals)) <= 1
    )

    conn = sqlite3.connect(DB)
    _ensure_history_table(conn)

    from datetime import datetime, timezone
    cur = conn.execute(
        """
        INSERT INTO arb_history(
            ts, question, output, verdict, final_score,
            accuracy_score, logic_score, completeness_score, consensus
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            datetime.now(timezone.utc).isoformat(),
            result.get("question", "")[:1000],
            result.get("output",   "")[:1000],
            result.get("status",   "UNKNOWN"),
            result.get("overall_score", 0.0),
            scores.get("accuracy"),
            scores.get("logic"),
            scores.get("completeness"),
            consensus,
        ),
    )
    row_id = cur.lastrowid
    conn.commit()
    conn.close()
    return row_id


def get_recent(n: int = 20) -> list[dict]:
    """Return the N most recent arbitration records as a list of dicts."""
    conn = sqlite3.connect(DB)
    _ensure_history_table(conn)
    rows = conn.execute(
        "SELECT * FROM arb_history ORDER BY id DESC LIMIT ?", (n,)
    ).fetchall()
    cols = [
        "id", "ts", "question", "output", "verdict", "final_score",
        "accuracy_score", "logic_score", "completeness_score", "consensus",
    ]
    conn.close()
    return [dict(zip(cols, r)) for r in rows]


def get_stats() -> dict:
    """
    Return aggregate statistics across all stored arbitrations.

    Returns
    -------
    {
        "total": int,
        "avg_final_score": float,
        "avg_accuracy_score": float,
        "avg_logic_score": float,
        "avg_completeness_score": float,
        "consensus_rate": float,          # 0.0 – 1.0
        "verdict_distribution": {
            "APPROVED": int,
            "REVIEW":   int,
            "REJECTED": int,
        },
    }
    """
    conn = sqlite3.connect(DB)
    _ensure_history_table(conn)

    row = conn.execute(
        """
        SELECT
            COUNT(*)                       AS total,
            AVG(final_score)               AS avg_final,
            AVG(accuracy_score)            AS avg_acc,
            AVG(logic_score)               AS avg_log,
            AVG(completeness_score)        AS avg_comp,
            AVG(CAST(consensus AS REAL))   AS consensus_rate
        FROM arb_history
        """
    ).fetchone()

    verdicts = conn.execute(
        "SELECT verdict, COUNT(*) FROM arb_history GROUP BY verdict"
    ).fetchall()

    conn.close()

    total, avg_final, avg_acc, avg_log, avg_comp, cons_rate = row

    return {
        "total":                 total or 0,
        "avg_final_score":       round(avg_final or 0.0, 3),
        "avg_accuracy_score":    round(avg_acc  or 0.0, 3),
        "avg_logic_score":       round(avg_log  or 0.0, 3),
        "avg_completeness_score":round(avg_comp or 0.0, 3),
        "consensus_rate":        round(cons_rate or 0.0, 4),
        "verdict_distribution":  {v: c for v, c in verdicts},
    }


def get_score_trend(last_n: int = 50) -> list[dict]:
    """
    Return average final score grouped by calendar day for the last `last_n` records.
    Useful for Streamlit line charts.
    """
    conn = sqlite3.connect(DB)
    _ensure_history_table(conn)
    rows = conn.execute(
        """
        SELECT SUBSTR(ts, 1, 10)  AS day,
               ROUND(AVG(final_score), 3) AS avg_score,
               COUNT(*)           AS count
        FROM   (SELECT * FROM arb_history ORDER BY id DESC LIMIT ?)
        GROUP  BY day
        ORDER  BY day
        """,
        (last_n,),
    ).fetchall()
    conn.close()
    return [{"day": r[0], "avg_score": r[1], "count": r[2]} for r in rows]
