"""
Drift detection: tracks a 7-run moving average of pass rate and judge score.
Fires an alert when performance is slowly declining even if no single run fails.

Usage:
    from drift_detector import check_drift
    alert = check_drift(prompt_version="v1.0")
    if alert:
        print(alert.message)
"""
import sqlite3
from pathlib import Path
from dataclasses import dataclass

DB = Path(__file__).parent.parent / "eval_results.db"
WINDOW = 7          # runs to include in moving average
DRIFT_THRESHOLD = 0.05   # alert if MA dropped by ≥5% from peak
JUDGE_THRESHOLD = 0.3    # alert if avg judge score dropped by ≥0.3


@dataclass
class DriftAlert:
    level: str          # "WARN" | "CRITICAL"
    message: str
    metric: str         # "pass_rate" | "judge_score" | "both"
    peak: float
    current_ma: float
    drop: float
    window_runs: list[str]   # run IDs in the window


def _get_recent_runs(prompt_version: str, n: int = WINDOW) -> list[dict]:
    """Fetch last N runs for a prompt version."""
    try:
        conn = sqlite3.connect(DB)
        cur = conn.execute(
            """SELECT run_id, timestamp, pass_rate, avg_judge_score
               FROM runs
               WHERE prompt_version = ?
               ORDER BY timestamp DESC
               LIMIT ?""",
            (prompt_version, n)
        )
        rows = cur.fetchall()
        cols = [d[0] for d in cur.description]
        conn.close()
        return [dict(zip(cols, r)) for r in rows]
    except Exception:
        return []


def check_drift(prompt_version: str, window: int = WINDOW) -> DriftAlert | None:
    """
    Check for slow performance drift over the last `window` runs.
    Returns a DriftAlert if drift is detected, else None.
    """
    runs = _get_recent_runs(prompt_version, window * 2)   # fetch extra for peak calc
    if len(runs) < 3:
        return None   # not enough data

    # The most recent `window` runs form the moving window
    recent = runs[:window]
    historical = runs[window:]   # older runs for peak

    recent_pass_rates = [r["pass_rate"] for r in recent]
    recent_judge = [r["avg_judge_score"] for r in recent if r.get("avg_judge_score")]

    ma_pass = sum(recent_pass_rates) / len(recent_pass_rates)
    ma_judge = sum(recent_judge) / len(recent_judge) if recent_judge else None

    # Peak from historical + recent (all available data)
    all_pass = [r["pass_rate"] for r in runs]
    all_judge = [r["avg_judge_score"] for r in runs if r.get("avg_judge_score")]
    peak_pass = max(all_pass)
    peak_judge = max(all_judge) if all_judge else None

    drop_pass = peak_pass - ma_pass
    drop_judge = (peak_judge - ma_judge) if (peak_judge and ma_judge) else 0

    window_ids = [r["run_id"] for r in recent]

    # Determine alert level
    alerts = []
    if drop_pass >= DRIFT_THRESHOLD:
        alerts.append(("pass_rate", drop_pass))
    if drop_judge >= JUDGE_THRESHOLD:
        alerts.append(("judge_score", drop_judge))

    if not alerts:
        return None

    metric = "both" if len(alerts) > 1 else alerts[0][0]
    level = "CRITICAL" if drop_pass >= DRIFT_THRESHOLD * 2 or drop_judge >= JUDGE_THRESHOLD * 2 else "WARN"

    lines = [f"[DRIFT {level}] Prompt {prompt_version}"]
    for m, drop in alerts:
        if m == "pass_rate":
            lines.append(f"  Pass rate MA: {ma_pass:.1%}  (peak: {peak_pass:.1%}, drop: {drop:.1%})")
        else:
            lines.append(f"  Judge score MA: {ma_judge:.2f}/5  (peak: {peak_judge:.2f}/5, drop: {drop:.2f})")
    lines.append(f"  Window: last {len(recent)} runs — {', '.join(window_ids)}")

    return DriftAlert(
        level=level,
        message="\n".join(lines),
        metric=metric,
        peak=peak_pass,
        current_ma=ma_pass,
        drop=drop_pass,
        window_runs=window_ids,
    )


def print_trend(prompt_version: str, n: int = 10):
    """Print a simple ASCII trend chart of the last N runs."""
    runs = _get_recent_runs(prompt_version, n)
    if not runs:
        print("No runs found.")
        return
    runs.reverse()   # oldest → newest

    print(f"\nPass rate trend for {prompt_version} (last {len(runs)} runs)")
    print("─" * 55)
    for r in runs:
        bar_len = int(r["pass_rate"] * 30)
        bar = "█" * bar_len + "░" * (30 - bar_len)
        ts = r["timestamp"][:16]
        judge = f" J:{r['avg_judge_score']:.1f}" if r.get("avg_judge_score") else ""
        print(f"  {ts}  [{bar}] {r['pass_rate']:.0%}{judge}")
    print()

    alert = check_drift(prompt_version)
    if alert:
        print(alert.message)
    else:
        print("✓ No drift detected.")


if __name__ == "__main__":
    import sys
    version = sys.argv[1] if len(sys.argv) > 1 else "v1.0"
    print_trend(version)
