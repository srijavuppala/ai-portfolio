"""
Training progress tracker.

Reads training logs from a local JSONL file (one JSON object per line with
keys: epoch, step, loss, learning_rate, timestamp) and computes/displays
training metrics. Works without W&B; falls back to parsing stdout-style logs.

Usage:
  python src/training_monitor.py                       # reads training_log.jsonl
  python src/training_monitor.py --log path/to/log    # custom log path
  python src/training_monitor.py --stdout              # read from stdin (piped)
"""
import json
import re
import sys
import time
import argparse
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional

DEFAULT_LOG = Path(__file__).parent.parent / "training_log.jsonl"

# ── Log parsing ──────────────────────────────────────────────────────────────

def parse_jsonl_log(path: Path) -> list[dict]:
    """
    Parse a structured JSONL training log.
    Expected keys: step, epoch, loss, learning_rate, timestamp (optional).
    """
    records = []
    if not path.exists():
        return records
    with open(path, encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                # Try to extract key=value pairs from HF-style stdout logs
                parsed = _parse_stdout_line(line)
                if parsed:
                    records.append(parsed)
    return records


def parse_stdout_log(text: str) -> list[dict]:
    """
    Parse HuggingFace Trainer stdout-style log lines, e.g.:
      {'loss': 0.9234, 'learning_rate': 0.0002, 'epoch': 1.0, 'step': 100}
    """
    records = []
    for line in text.splitlines():
        parsed = _parse_stdout_line(line)
        if parsed:
            records.append(parsed)
    return records


_KV_RE = re.compile(r"'(\w+)':\s*([\d.e+\-]+)")

def _parse_stdout_line(line: str) -> Optional[dict]:
    """Extract numeric k/v pairs from a log line."""
    matches = _KV_RE.findall(line)
    if not matches:
        return None
    record = {}
    for key, val in matches:
        try:
            record[key] = float(val)
        except ValueError:
            pass
    return record if record else None


# ── Metrics computation ──────────────────────────────────────────────────────

def compute_metrics(records: list[dict]) -> dict:
    """
    Derive summary metrics from a list of log records:
      - smoothed loss curve
      - training speed (samples/sec)
      - estimated time remaining
    """
    if not records:
        return {}

    # Filter to records that have loss
    loss_records = [r for r in records if "loss" in r]
    if not loss_records:
        return {"error": "No loss values found in log"}

    losses = [r["loss"] for r in loss_records]
    steps = [int(r.get("step", i)) for i, r in enumerate(loss_records)]
    epochs = [r.get("epoch", 0) for r in loss_records]

    # Exponential moving average for smoothed loss
    alpha = 0.1
    smoothed = []
    s = losses[0]
    for l in losses:
        s = alpha * l + (1 - alpha) * s
        smoothed.append(round(s, 6))

    # Training speed
    timestamps = [r.get("timestamp") for r in records if "timestamp" in r]
    samples_per_sec = None
    eta_seconds = None

    if len(timestamps) >= 2:
        try:
            t0 = datetime.fromisoformat(timestamps[0])
            t1 = datetime.fromisoformat(timestamps[-1])
            elapsed = (t1 - t0).total_seconds()
            total_steps_seen = max(steps) - min(steps) if steps else 0
            if elapsed > 0 and total_steps_seen > 0:
                samples_per_sec = round(total_steps_seen / elapsed, 2)
        except (ValueError, TypeError):
            pass

    max_epoch = max(epochs) if epochs else 0
    total_epochs = max(r.get("total_epochs", 3) for r in records if "total_epochs" in r) or 3

    if samples_per_sec and max_epoch > 0:
        steps_remaining = (total_epochs - max_epoch) * (max(steps) / max_epoch) if max_epoch else 0
        eta_seconds = int(steps_remaining / samples_per_sec) if samples_per_sec else None

    return {
        "total_steps": max(steps) if steps else 0,
        "latest_loss": round(losses[-1], 6),
        "best_loss": round(min(losses), 6),
        "smoothed_loss": smoothed,
        "loss_curve": losses,
        "steps": steps,
        "max_epoch": round(max(epochs), 2) if epochs else 0,
        "samples_per_sec": samples_per_sec,
        "eta_seconds": eta_seconds,
        "eta_human": str(timedelta(seconds=eta_seconds)) if eta_seconds else None,
    }


# ── Display ──────────────────────────────────────────────────────────────────

def _sparkline(values: list[float], width: int = 30) -> str:
    """ASCII sparkline for a list of floats."""
    chars = "▁▂▃▄▅▆▇█"
    if not values:
        return ""
    mn, mx = min(values), max(values)
    rng = mx - mn or 1
    sampled = values
    if len(values) > width:
        step = len(values) / width
        sampled = [values[int(i * step)] for i in range(width)]
    return "".join(chars[min(7, int((v - mn) / rng * 7))] for v in sampled)


def print_summary(metrics: dict):
    if "error" in metrics:
        print(f"Error: {metrics['error']}")
        return
    print("\n" + "=" * 50)
    print("Training Monitor Summary")
    print("=" * 50)
    print(f"  Steps completed  : {metrics['total_steps']}")
    print(f"  Current epoch    : {metrics['max_epoch']}")
    print(f"  Latest loss      : {metrics['latest_loss']}")
    print(f"  Best loss        : {metrics['best_loss']}")
    if metrics.get("samples_per_sec"):
        print(f"  Speed            : {metrics['samples_per_sec']} steps/sec")
    if metrics.get("eta_human"):
        print(f"  ETA              : {metrics['eta_human']}")
    if metrics.get("loss_curve"):
        spark = _sparkline(metrics["loss_curve"])
        print(f"  Loss trend       : {spark}")
    print("=" * 50)


def plot_loss_curve(metrics: dict):
    """Attempt to plot loss curve with matplotlib; fall back to ASCII."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(10, 4))
        ax.plot(metrics["steps"], metrics["loss_curve"], alpha=0.4, label="Raw loss", color="steelblue")
        ax.plot(metrics["steps"], metrics["smoothed_loss"], label="Smoothed (EMA)", color="navy", linewidth=2)
        ax.set_xlabel("Step")
        ax.set_ylabel("Loss")
        ax.set_title("Training Loss Curve")
        ax.legend()
        ax.grid(True, alpha=0.3)
        out_path = DEFAULT_LOG.parent / "loss_curve.png"
        plt.tight_layout()
        plt.savefig(out_path, dpi=120)
        plt.close()
        print(f"Loss curve saved to {out_path}")
    except ImportError:
        print("matplotlib not installed — showing ASCII sparkline only")
        spark = _sparkline(metrics.get("loss_curve", []))
        print(f"Loss trend: {spark}")


def watch(log_path: Path, interval_sec: int = 5):
    """Tail the log file and refresh metrics every `interval_sec` seconds."""
    print(f"Watching {log_path} (Ctrl-C to stop)...")
    try:
        while True:
            records = parse_jsonl_log(log_path)
            metrics = compute_metrics(records)
            print(f"\r[{datetime.now().strftime('%H:%M:%S')}] "
                  f"step={metrics.get('total_steps', 0)} "
                  f"loss={metrics.get('latest_loss', '—')} "
                  f"epoch={metrics.get('max_epoch', '—')} "
                  f"ETA={metrics.get('eta_human', '—')}",
                  end="", flush=True)
            time.sleep(interval_sec)
    except KeyboardInterrupt:
        print("\nStopped.")


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Training progress monitor")
    parser.add_argument("--log", default=str(DEFAULT_LOG), help="Path to training_log.jsonl")
    parser.add_argument("--stdout", action="store_true", help="Read logs from stdin")
    parser.add_argument("--watch", action="store_true", help="Tail log file continuously")
    parser.add_argument("--plot", action="store_true", help="Save loss curve plot (requires matplotlib)")
    args = parser.parse_args()

    if args.stdout:
        text = sys.stdin.read()
        records = parse_stdout_log(text)
    else:
        log_path = Path(args.log)
        if args.watch:
            watch(log_path)
            return
        records = parse_jsonl_log(log_path)

    if not records:
        print(f"No log records found in {args.log}")
        print("Tip: pipe HuggingFace Trainer output with --stdout, or write structured JSONL to training_log.jsonl")
        return

    metrics = compute_metrics(records)
    print_summary(metrics)

    if args.plot:
        plot_loss_curve(metrics)


if __name__ == "__main__":
    main()
