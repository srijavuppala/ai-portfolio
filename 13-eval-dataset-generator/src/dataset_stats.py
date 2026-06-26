"""Dataset quality metrics: label distribution, duplicates, length stats, HTML report."""
import json
import hashlib
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Optional

DB = Path(__file__).parent.parent / "eval_gen.db"


# ---------------------------------------------------------------------------
# Core stats functions
# ---------------------------------------------------------------------------

def _load_jsonl(path: str) -> list[dict]:
    entries = []
    with open(path) as fh:
        for raw in fh:
            raw = raw.strip()
            if raw:
                try:
                    entries.append(json.loads(raw))
                except json.JSONDecodeError:
                    pass
    return entries


def label_distribution(entries: list[dict], label_field: str = "failure_type") -> dict:
    """Count occurrences of each label value."""
    labels = [e.get(label_field) or "ok" for e in entries]
    counts = Counter(labels)
    total = len(labels)
    return {
        "counts": dict(counts),
        "total": total,
        "most_common": counts.most_common(1)[0][0] if counts else None,
        "class_balance": {k: round(v / total, 4) for k, v in counts.items()} if total else {},
        "is_balanced": _is_balanced(counts),
    }


def _is_balanced(counts: Counter, threshold: float = 0.2) -> bool:
    """Balanced if no single class exceeds (1/n_classes + threshold)."""
    if not counts:
        return True
    n = len(counts)
    expected = 1.0 / n
    return all(abs(v / counts.total() - expected) <= threshold for v in counts.values())


def difficulty_distribution(entries: list[dict], field: str = "difficulty") -> dict:
    """Distribution of easy/medium/hard (or any difficulty label)."""
    vals = [e.get(field) for e in entries if e.get(field)]
    if not vals:
        return {"available": False}
    counts = Counter(vals)
    return {"available": True, "counts": dict(counts), "total": len(vals)}


def length_stats(entries: list[dict], input_field: str = "prompt", output_field: str = "expected_output") -> dict:
    """Avg, min, max, p90 token/char lengths for inputs and outputs."""
    def _stats(texts):
        lens = [len(t) for t in texts if t]
        if not lens:
            return {}
        lens.sort()
        return {
            "count": len(lens),
            "avg": round(sum(lens) / len(lens), 1),
            "min": lens[0],
            "max": lens[-1],
            "p50": lens[len(lens) // 2],
            "p90": lens[int(len(lens) * 0.9)],
        }

    inputs  = [e.get(input_field, "") or "" for e in entries]
    outputs = [e.get(output_field, "") or "" for e in entries]
    return {
        "input":  _stats(inputs),
        "output": _stats(outputs),
    }


def detect_duplicates(entries: list[dict], field: str = "prompt") -> dict:
    """Hash-based exact duplicate detection."""
    hashes = []
    hash_to_indices: dict[str, list[int]] = {}

    for i, e in enumerate(entries):
        text = (e.get(field) or "").strip().lower()
        h = hashlib.md5(text.encode()).hexdigest()
        hashes.append(h)
        hash_to_indices.setdefault(h, []).append(i)

    duplicate_groups = {h: idxs for h, idxs in hash_to_indices.items() if len(idxs) > 1}
    n_duplicates = sum(len(v) - 1 for v in duplicate_groups.values())

    return {
        "total": len(entries),
        "unique": len(hash_to_indices),
        "exact_duplicates": n_duplicates,
        "duplicate_rate": round(n_duplicates / len(entries), 4) if entries else 0,
        "duplicate_groups": [
            {"count": len(idxs), "indices": idxs}
            for idxs in duplicate_groups.values()
        ],
    }


def confidence_stats(entries: list[dict], field: str = "auto_label_confidence") -> dict:
    vals = [e.get(field) for e in entries if e.get(field) is not None]
    if not vals:
        return {}
    vals.sort()
    return {
        "count": len(vals),
        "avg": round(sum(vals) / len(vals), 4),
        "min": round(vals[0], 4),
        "max": round(vals[-1], 4),
        "below_0_7": sum(1 for v in vals if v < 0.7),
        "above_0_9": sum(1 for v in vals if v >= 0.9),
    }


# ---------------------------------------------------------------------------
# DB-backed stats (when using SQLite pipeline)
# ---------------------------------------------------------------------------

def _load_from_db(status_filter: Optional[str] = None) -> list[dict]:
    if not DB.exists():
        return []
    c = sqlite3.connect(DB)
    if status_filter:
        rows = c.execute(
            "SELECT prompt, expected_output, auto_label_confidence, failure_type, status FROM eval_cases WHERE status=?",
            (status_filter,),
        ).fetchall()
    else:
        rows = c.execute(
            "SELECT prompt, expected_output, auto_label_confidence, failure_type, status FROM eval_cases"
        ).fetchall()
    c.close()
    return [
        {
            "prompt": r[0],
            "expected_output": r[1],
            "auto_label_confidence": r[2],
            "failure_type": r[3],
            "status": r[4],
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Report generator
# ---------------------------------------------------------------------------

def generate_report(source: str = "db", jsonl_path: Optional[str] = None, output_path: Optional[str] = None) -> str:
    """Generate an HTML report with all dataset quality stats.

    Args:
        source:      "db" to read from SQLite, "file" to read from jsonl_path.
        jsonl_path:  Required when source="file".
        output_path: Where to write the HTML. Defaults to dataset_report.html in project root.

    Returns:
        Absolute path to the generated HTML file.
    """
    if source == "file" and jsonl_path:
        entries = _load_jsonl(jsonl_path)
    else:
        entries = _load_from_db()

    if not entries:
        raise ValueError("No entries found. Run the pipeline first.")

    label_dist  = label_distribution(entries)
    diff_dist   = difficulty_distribution(entries)
    len_stats   = length_stats(entries)
    dupes       = detect_duplicates(entries)
    conf_stats  = confidence_stats(entries)

    # Compute a simple quality score for the dataset
    issues = []
    if not label_dist["is_balanced"]:
        issues.append("Label distribution is imbalanced — consider oversampling minority classes.")
    if dupes["duplicate_rate"] > 0.05:
        issues.append(f"Duplicate rate is {dupes['duplicate_rate']:.1%} — deduplicate before training.")
    if conf_stats.get("avg", 1.0) < 0.75:
        issues.append("Average auto-label confidence is low — increase human review coverage.")

    out_path = Path(output_path) if output_path else Path(__file__).parent.parent / "dataset_report.html"

    html = _build_html(label_dist, diff_dist, len_stats, dupes, conf_stats, issues, len(entries))
    out_path.write_text(html, encoding="utf-8")
    return str(out_path)


def _bar(counts: dict, total: int) -> str:
    rows = ""
    for label, count in sorted(counts.items(), key=lambda x: -x[1]):
        pct = count / total * 100 if total else 0
        rows += f"""
        <tr>
          <td>{label}</td>
          <td>{count}</td>
          <td>{pct:.1f}%</td>
          <td><div style="background:#4f8ef7;height:16px;width:{pct:.0f}%;border-radius:3px"></div></td>
        </tr>"""
    return rows


def _build_html(label_dist, diff_dist, len_stats, dupes, conf_stats, issues, total_entries) -> str:
    issue_html = "".join(f"<li style='color:#c0392b'>{i}</li>" for i in issues) if issues else "<li style='color:#27ae60'>No major issues detected.</li>"

    label_rows  = _bar(label_dist["counts"], label_dist["total"])
    diff_rows   = _bar(diff_dist["counts"], diff_dist["total"]) if diff_dist.get("available") else "<tr><td colspan='4'>Not available</td></tr>"

    inp = len_stats.get("input", {})
    out = len_stats.get("output", {})

    return f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>Dataset Quality Report</title>
  <style>
    body {{ font-family: system-ui, sans-serif; max-width: 960px; margin: 40px auto; padding: 0 20px; color: #222; }}
    h1 {{ color: #1a1a2e; }} h2 {{ color: #16213e; border-bottom: 2px solid #4f8ef7; padding-bottom: 6px; }}
    table {{ width: 100%; border-collapse: collapse; margin: 16px 0; }}
    th, td {{ text-align: left; padding: 8px 12px; border-bottom: 1px solid #eee; }}
    th {{ background: #f4f6fb; font-weight: 600; }}
    .metric {{ display: inline-block; background: #f4f6fb; border-radius: 8px; padding: 16px 24px; margin: 8px; text-align: center; }}
    .metric .val {{ font-size: 2em; font-weight: 700; color: #4f8ef7; }}
    .metric .lbl {{ font-size: 0.85em; color: #666; }}
    ul {{ margin: 0; padding-left: 20px; }}
  </style>
</head>
<body>
  <h1>Eval Dataset Quality Report</h1>
  <p>Generated: <strong>{__import__('datetime').datetime.now().isoformat(timespec='seconds')}</strong></p>

  <div>
    <span class="metric"><div class="val">{total_entries}</div><div class="lbl">Total entries</div></span>
    <span class="metric"><div class="val">{dupes['unique']}</div><div class="lbl">Unique</div></span>
    <span class="metric"><div class="val">{dupes['exact_duplicates']}</div><div class="lbl">Exact duplicates</div></span>
    <span class="metric"><div class="val">{conf_stats.get('avg', 'N/A')}</div><div class="lbl">Avg confidence</div></span>
  </div>

  <h2>Quality Issues</h2>
  <ul>{issue_html}</ul>

  <h2>Label Distribution</h2>
  <p>Balanced: <strong>{'Yes' if label_dist['is_balanced'] else 'No'}</strong></p>
  <table><tr><th>Label</th><th>Count</th><th>%</th><th>Distribution</th></tr>{label_rows}</table>

  <h2>Difficulty Distribution</h2>
  <table><tr><th>Level</th><th>Count</th><th>%</th><th>Distribution</th></tr>{diff_rows}</table>

  <h2>Length Statistics (characters)</h2>
  <table>
    <tr><th>Field</th><th>Count</th><th>Avg</th><th>Min</th><th>Max</th><th>p50</th><th>p90</th></tr>
    <tr><td>Input (prompt)</td><td>{inp.get('count','N/A')}</td><td>{inp.get('avg','N/A')}</td><td>{inp.get('min','N/A')}</td><td>{inp.get('max','N/A')}</td><td>{inp.get('p50','N/A')}</td><td>{inp.get('p90','N/A')}</td></tr>
    <tr><td>Output (expected)</td><td>{out.get('count','N/A')}</td><td>{out.get('avg','N/A')}</td><td>{out.get('min','N/A')}</td><td>{out.get('max','N/A')}</td><td>{out.get('p50','N/A')}</td><td>{out.get('p90','N/A')}</td></tr>
  </table>

  <h2>Duplicate Analysis</h2>
  <p>Duplicate rate: <strong>{dupes['duplicate_rate']:.1%}</strong> ({dupes['exact_duplicates']} of {dupes['total']} entries)</p>

  <h2>Auto-Label Confidence</h2>
  <table>
    <tr><th>Metric</th><th>Value</th></tr>
    <tr><td>Average</td><td>{conf_stats.get('avg', 'N/A')}</td></tr>
    <tr><td>Min</td><td>{conf_stats.get('min', 'N/A')}</td></tr>
    <tr><td>Max</td><td>{conf_stats.get('max', 'N/A')}</td></tr>
    <tr><td>Low confidence (&lt;0.70)</td><td>{conf_stats.get('below_0_7', 'N/A')}</td></tr>
    <tr><td>High confidence (&ge;0.90)</td><td>{conf_stats.get('above_0_9', 'N/A')}</td></tr>
  </table>
</body>
</html>"""


if __name__ == "__main__":
    path = generate_report(source="db")
    print(f"Report written to: {path}")
