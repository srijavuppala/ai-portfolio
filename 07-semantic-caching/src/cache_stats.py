"""Cache analytics module for the semantic caching proxy.

Tracks every request in SQLite with hit/miss status, similarity score,
model, latency, and estimated cost savings. Provides aggregate stats
and top-cached-prompts queries.

Schema
------
cache_logs(id, ts, prompt_hash, cache_hit, similarity_score, model,
           latency_ms, cost_saved_usd)
"""
from __future__ import annotations

import hashlib
import os
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "cache_analytics.db"

# ---------------------------------------------------------------------------
# Cost constants (approximate, USD per 1K tokens, May 2025 OpenAI pricing)
# ---------------------------------------------------------------------------
_COST_PER_1K: dict[str, float] = {
    "gpt-4o":        0.005,
    "gpt-4o-mini":   0.00015,
    "gpt-4-turbo":   0.010,
    "gpt-4":         0.030,
    "gpt-3.5-turbo": 0.0005,
}
_DEFAULT_COST_PER_1K = 0.001  # fallback for unknown models

# Assume an average response is ~300 tokens when cached
_AVG_RESPONSE_TOKENS = 300


def _init_db() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS cache_logs (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            ts              TEXT    DEFAULT (datetime('now')),
            prompt_hash     TEXT    NOT NULL,
            cache_hit       INTEGER NOT NULL,   -- 1 = HIT, 0 = MISS
            similarity_score REAL   NOT NULL,
            model           TEXT    NOT NULL,
            latency_ms      REAL    NOT NULL,
            cost_saved_usd  REAL    NOT NULL DEFAULT 0.0
        );

        CREATE INDEX IF NOT EXISTS idx_cache_logs_ts
            ON cache_logs(ts);

        CREATE INDEX IF NOT EXISTS idx_cache_logs_prompt_hash
            ON cache_logs(prompt_hash);

        -- Materialised cache entry hit counts (updated on every HIT)
        CREATE TABLE IF NOT EXISTS prompt_hit_counts (
            prompt_hash TEXT PRIMARY KEY,
            prompt_preview TEXT,
            hit_count   INTEGER DEFAULT 0,
            last_hit_ts TEXT
        );
    """)
    conn.commit()
    conn.close()


_init_db()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _prompt_hash(prompt: str) -> str:
    return hashlib.sha256(prompt.encode()).hexdigest()[:16]


def _cost_saved(model: str, tokens: int) -> float:
    """Estimate cost saved by serving from cache instead of calling the API."""
    rate = _COST_PER_1K.get(model, _DEFAULT_COST_PER_1K)
    return round(rate * tokens / 1000, 8)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def log_request(
    prompt: str,
    hit: bool,
    similarity: float,
    model: str,
    latency_ms: float,
    tokens: int = _AVG_RESPONSE_TOKENS,
) -> None:
    """Record a single proxy request in cache_logs.

    Parameters
    ----------
    prompt:
        The raw user prompt text (stored only as a hash for privacy).
    hit:
        True if the request was served from cache.
    similarity:
        Cosine similarity of the nearest cached embedding.
    model:
        OpenAI model name (e.g. "gpt-4o-mini").
    latency_ms:
        End-to-end request latency in milliseconds.
    tokens:
        Estimated response token count (used for cost calculation on HITs).
    """
    phash = _prompt_hash(prompt)
    saved = _cost_saved(model, tokens) if hit else 0.0

    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """INSERT INTO cache_logs
           (prompt_hash, cache_hit, similarity_score, model, latency_ms, cost_saved_usd)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (phash, int(hit), similarity, model, latency_ms, saved),
    )

    if hit:
        # Upsert hit count — store a short preview of the prompt for the UI
        preview = prompt[:120].replace("\n", " ")
        conn.execute(
            """INSERT INTO prompt_hit_counts (prompt_hash, prompt_preview, hit_count, last_hit_ts)
               VALUES (?, ?, 1, datetime('now'))
               ON CONFLICT(prompt_hash) DO UPDATE SET
                 hit_count = hit_count + 1,
                 last_hit_ts = datetime('now')""",
            (phash, preview),
        )

    conn.commit()
    conn.close()


def get_stats() -> dict:
    """Return aggregate cache statistics.

    Returns
    -------
    dict with keys:
        total_requests, cache_hits, cache_misses, hit_rate,
        avg_similarity_on_hits, total_cost_saved_usd,
        avg_latency_hit_ms, avg_latency_miss_ms, requests_served
    """
    conn = sqlite3.connect(DB_PATH)

    total = conn.execute("SELECT COUNT(*) FROM cache_logs").fetchone()[0]
    hits  = conn.execute(
        "SELECT COUNT(*) FROM cache_logs WHERE cache_hit=1"
    ).fetchone()[0]
    misses = total - hits

    avg_sim = conn.execute(
        "SELECT AVG(similarity_score) FROM cache_logs WHERE cache_hit=1"
    ).fetchone()[0] or 0.0

    total_saved = conn.execute(
        "SELECT SUM(cost_saved_usd) FROM cache_logs"
    ).fetchone()[0] or 0.0

    avg_lat_hit = conn.execute(
        "SELECT AVG(latency_ms) FROM cache_logs WHERE cache_hit=1"
    ).fetchone()[0] or 0.0

    avg_lat_miss = conn.execute(
        "SELECT AVG(latency_ms) FROM cache_logs WHERE cache_hit=0"
    ).fetchone()[0] or 0.0

    conn.close()

    return {
        "total_requests":        total,
        "cache_hits":            hits,
        "cache_misses":          misses,
        "hit_rate":              round(hits / total, 4) if total else 0.0,
        "avg_similarity_on_hits": round(avg_sim, 4),
        "total_cost_saved_usd":  round(total_saved, 6),
        "avg_latency_hit_ms":    round(avg_lat_hit, 2),
        "avg_latency_miss_ms":   round(avg_lat_miss, 2),
        "requests_served":       total,
    }


def get_top_cached_prompts(n: int = 10) -> list[dict]:
    """Return the *n* most frequently cache-hit prompts.

    Returns
    -------
    List of dicts with keys: prompt_hash, prompt_preview, hit_count, last_hit_ts
    """
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        """SELECT prompt_hash, prompt_preview, hit_count, last_hit_ts
           FROM prompt_hit_counts
           ORDER BY hit_count DESC
           LIMIT ?""",
        (n,),
    ).fetchall()
    conn.close()
    return [
        {
            "prompt_hash":    row[0],
            "prompt_preview": row[1],
            "hit_count":      row[2],
            "last_hit_ts":    row[3],
        }
        for row in rows
    ]


def get_hit_rate_over_time(bucket: str = "hour") -> list[dict]:
    """Return hit rate bucketed by time for charting.

    Parameters
    ----------
    bucket:
        SQLite strftime format string fragment. Use 'hour' for hourly
        buckets or 'day' for daily buckets.

    Returns
    -------
    List of dicts: {period, total, hits, hit_rate}
    """
    fmt = "%Y-%m-%d %H:00" if bucket == "hour" else "%Y-%m-%d"
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        f"""SELECT strftime('{fmt}', ts) as period,
                   COUNT(*) as total,
                   SUM(cache_hit) as hits
            FROM cache_logs
            GROUP BY period
            ORDER BY period""",
    ).fetchall()
    conn.close()
    return [
        {
            "period":   row[0],
            "total":    row[1],
            "hits":     row[2],
            "hit_rate": round(row[2] / row[1], 4) if row[1] else 0.0,
        }
        for row in rows
    ]


def get_similarity_distribution(bins: int = 20) -> list[dict]:
    """Return the distribution of similarity scores on cache HITs.

    Returns
    -------
    List of {bin_start, bin_end, count} for histogram rendering.
    """
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT similarity_score FROM cache_logs WHERE cache_hit=1"
    ).fetchall()
    conn.close()

    if not rows:
        return []

    scores = [r[0] for r in rows]
    min_s, max_s = min(scores), max(scores)
    width = (max_s - min_s) / bins if max_s > min_s else 0.05

    histogram: list[dict] = []
    for i in range(bins):
        lo = min_s + i * width
        hi = lo + width
        count = sum(1 for s in scores if lo <= s < hi)
        histogram.append({"bin_start": round(lo, 3), "bin_end": round(hi, 3), "count": count})

    return histogram


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import json

    print("Cache Analytics Stats")
    print("=" * 40)
    stats = get_stats()
    for k, v in stats.items():
        print(f"  {k}: {v}")

    print("\nTop Cached Prompts")
    print("=" * 40)
    top = get_top_cached_prompts(5)
    for entry in top:
        print(f"  [{entry['hit_count']}x] {entry['prompt_preview'][:60]}...")
