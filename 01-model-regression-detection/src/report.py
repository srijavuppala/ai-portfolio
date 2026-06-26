"""Generate a self-contained HTML diff report from an eval run result."""
from pathlib import Path
from datetime import datetime


def _score_color(score: int) -> str:
    colors = {5: "#22c55e", 4: "#84cc16", 3: "#f59e0b", 2: "#f97316", 1: "#ef4444"}
    return colors.get(score, "#94a3b8")


def _status_badge(status: str) -> str:
    badges = {
        "PASS": '<span style="background:#22c55e;color:#fff;padding:3px 10px;border-radius:4px;font-weight:700">✓ PASS</span>',
        "WARN": '<span style="background:#f59e0b;color:#fff;padding:3px 10px;border-radius:4px;font-weight:700">⚠ WARN</span>',
        "FAIL": '<span style="background:#ef4444;color:#fff;padding:3px 10px;border-radius:4px;font-weight:700">✗ FAIL</span>',
    }
    return badges.get(status, status)


def generate_html_report(result: dict, output_path: str = None) -> str:
    """
    Generate an HTML report from an eval run result dict.
    Returns the HTML string; also writes to output_path if provided.
    """
    cases = result.get("cases", [])
    regressions = set(result.get("regressions", []))
    improvements = set(result.get("improvements", []))

    # Build case rows
    rows = []
    for c in cases:
        cid = c["id"]
        passed = c["passed"]
        judge = c.get("judge_score", "-")
        reasoning = c.get("judge_reasoning", "")
        bg = "#f0fdf4" if passed else "#fff1f2"
        flag = ""
        if cid in regressions:
            flag = '<span style="color:#ef4444;font-weight:700">↓ REGRESSION</span>'
        elif cid in improvements:
            flag = '<span style="color:#22c55e;font-weight:700">↑ IMPROVED</span>'

        rows.append(f"""
        <tr style="background:{bg}">
          <td style="padding:8px 12px;font-family:monospace">{cid}</td>
          <td style="padding:8px 12px">{c['expected']}</td>
          <td style="padding:8px 12px;{'color:#22c55e;font-weight:600' if passed else 'color:#ef4444;font-weight:600'}">{c['actual']}</td>
          <td style="padding:8px 12px;text-align:center">{'✓' if passed else '✗'}</td>
          <td style="padding:8px 12px;text-align:center">
            <span style="background:{_score_color(int(judge)) if isinstance(judge,int) else '#94a3b8'};
                         color:#fff;border-radius:50%;width:24px;height:24px;
                         display:inline-flex;align-items:center;justify-content:center;font-weight:700">
              {judge}
            </span>
          </td>
          <td style="padding:8px 12px;font-size:13px;color:#64748b">{reasoning}</td>
          <td style="padding:8px 12px">{flag}</td>
        </tr>""")

    delta = result.get("delta", 0)
    delta_str = f"{delta:+.1%}" if delta != 0 else "—"
    delta_color = "#22c55e" if delta > 0 else ("#ef4444" if delta < 0 else "#64748b")

    judge_score = result.get("avg_judge_score", 0)
    judge_bar = int(judge_score / 5 * 100)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Eval Report — {result.get('run_id', 'unknown')}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
         background: #f8fafc; color: #1e293b; padding: 32px; }}
  h1 {{ font-size: 24px; font-weight: 700; margin-bottom: 4px; }}
  .meta {{ color: #64748b; font-size: 14px; margin-bottom: 24px; }}
  .cards {{ display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 32px; }}
  .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 8px;
           padding: 16px 24px; min-width: 160px; }}
  .card .label {{ font-size: 12px; color: #94a3b8; text-transform: uppercase;
                  letter-spacing: .05em; margin-bottom: 4px; }}
  .card .value {{ font-size: 28px; font-weight: 700; }}
  .card .sub {{ font-size: 13px; color: #64748b; margin-top: 2px; }}
  .section {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 8px;
              margin-bottom: 24px; overflow: hidden; }}
  .section-header {{ padding: 14px 20px; background: #f1f5f9; border-bottom: 1px solid #e2e8f0;
                     font-weight: 600; font-size: 15px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  th {{ padding: 10px 12px; text-align: left; background: #f8fafc; color: #64748b;
        font-size: 12px; text-transform: uppercase; letter-spacing: .04em;
        border-bottom: 1px solid #e2e8f0; }}
  tr + tr td {{ border-top: 1px solid #f1f5f9; }}
  .progress-bar {{ background: #e2e8f0; border-radius: 4px; height: 8px; overflow: hidden; }}
  .progress-fill {{ height: 100%; border-radius: 4px; background: #6366f1; }}
</style>
</head>
<body>

<h1>🔬 Eval Report</h1>
<div class="meta">
  Run ID: <strong>{result.get('run_id')}</strong> &nbsp;·&nbsp;
  Model: <strong>{result.get('model')}</strong> &nbsp;·&nbsp;
  Prompt: <strong>{result.get('prompt_version')}</strong> &nbsp;·&nbsp;
  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
</div>

<div style="margin-bottom:16px">{_status_badge(result.get('status','?'))}</div>

<div class="cards">
  <div class="card">
    <div class="label">Pass Rate</div>
    <div class="value">{result.get('pass_rate',0):.1%}</div>
    <div class="sub">{result.get('passed')}/{result.get('total')} cases</div>
  </div>
  <div class="card">
    <div class="label">Delta vs Previous</div>
    <div class="value" style="color:{delta_color}">{delta_str}</div>
    <div class="sub">pass rate change</div>
  </div>
  <div class="card">
    <div class="label">Judge Score</div>
    <div class="value">{judge_score:.1f}<span style="font-size:16px;color:#94a3b8">/5</span></div>
    <div class="progress-bar" style="margin-top:6px">
      <div class="progress-fill" style="width:{judge_bar}%"></div>
    </div>
  </div>
  <div class="card">
    <div class="label">Regressions</div>
    <div class="value" style="color:{'#ef4444' if result.get('regressions') else '#22c55e'}">{len(result.get('regressions',[]))}</div>
    <div class="sub">{len(result.get('improvements',[]))} improved</div>
  </div>
  <div class="card">
    <div class="label">Avg Latency</div>
    <div class="value">{result.get('avg_latency_ms',0):.0f}<span style="font-size:14px;color:#94a3b8">ms</span></div>
  </div>
  <div class="card">
    <div class="label">Cost</div>
    <div class="value">${result.get('cost_usd',0):.4f}</div>
    <div class="sub">this run</div>
  </div>
</div>

<div class="section">
  <div class="section-header">📋 Case Results</div>
  <table>
    <thead>
      <tr>
        <th>Case ID</th>
        <th>Expected</th>
        <th>Actual</th>
        <th>Pass</th>
        <th>Judge</th>
        <th>Reasoning</th>
        <th>Change</th>
      </tr>
    </thead>
    <tbody>
      {''.join(rows)}
    </tbody>
  </table>
</div>

<div style="margin-top:16px;font-size:12px;color:#94a3b8;text-align:center">
  Generated by Model Regression Detection System &nbsp;·&nbsp; Project 01
</div>

</body>
</html>"""

    if output_path:
        Path(output_path).write_text(html)
        print(f"Report written → {output_path}")

    return html


def save_report(result: dict) -> Path:
    """Save report to reports/ directory and return path."""
    reports_dir = Path(__file__).parent.parent / "reports"
    reports_dir.mkdir(exist_ok=True)
    run_id = result.get("run_id", "unknown").replace(":", "-")
    path = reports_dir / f"{run_id}.html"
    generate_html_report(result, str(path))
    return path
