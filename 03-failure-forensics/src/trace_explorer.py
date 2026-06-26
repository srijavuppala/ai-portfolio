"""
Streamlit trace explorer — timeline view, failure rates, root-cause drill-down.

Run:
    streamlit run src/trace_explorer.py
"""
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent))
from analyzer import diagnose, get_trace
from metrics import (
    get_slowest_steps,
    get_step_failure_rates,
    get_throughput_by_hour,
)

DB = Path(__file__).parent.parent / "traces.db"

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Failure Forensics — Trace Explorer",
    page_icon="🔬",
    layout="wide",
)
st.title("Failure Forensics — AI Pipeline Trace Explorer")

if not DB.exists():
    st.info("No traces database found. Run the pipeline first: `python src/run_demo.py`")
    st.stop()

# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------
conn = sqlite3.connect(DB)
traces_df = pd.read_sql(
    "SELECT trace_id, status, timestamp FROM traces ORDER BY timestamp DESC", conn
)
spans_df = pd.read_sql(
    "SELECT trace_id, name AS step, latency_ms, confidence, error FROM spans", conn
)
conn.close()

if traces_df.empty:
    st.info("No traces yet — run `python src/run_demo.py` to generate some.")
    st.stop()

# ---------------------------------------------------------------------------
# Top-level metrics row
# ---------------------------------------------------------------------------
total = len(traces_df)
failures = (traces_df["status"] == "failure").sum()
degraded = (traces_df["status"] == "degraded").sum()
success = (traces_df["status"] == "success").sum()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Traces", total)
c2.metric("Successful", success, delta=None)
c3.metric("Degraded", degraded, delta=None)
c4.metric("Failed", failures, delta=f"-{failures}" if failures else None)

st.markdown("---")

# ---------------------------------------------------------------------------
# Two-column layout: trace list | step metrics
# ---------------------------------------------------------------------------
left, right = st.columns([2, 1])

STATUS_COLOR = {"success": "🟢", "degraded": "🟡", "failure": "🔴", "pending": "⚪"}

with left:
    st.subheader("All Traces")
    display_df = traces_df.copy()
    display_df.insert(0, " ", display_df["status"].map(STATUS_COLOR).fillna("⚪"))
    st.dataframe(
        display_df[[" ", "trace_id", "status", "timestamp"]],
        use_container_width=True,
        height=260,
    )

with right:
    st.subheader("Step Failure Rates")
    rates = get_step_failure_rates(last_n=100)
    if rates:
        rate_df = pd.DataFrame(
            [{"Step": k, "Failure Rate": v} for k, v in rates.items()]
        )
        st.bar_chart(rate_df.set_index("Step")["Failure Rate"])
    else:
        st.caption("No metrics data yet — run `python src/run_demo.py`.")

# ---------------------------------------------------------------------------
# Timeline section
# ---------------------------------------------------------------------------
st.markdown("---")
st.subheader("Span Timeline")

if not spans_df.empty:
    # Horizontal bar chart: each row = one step in one trace
    # Use the last 10 traces to keep the chart legible
    recent_ids = traces_df["trace_id"].head(10).tolist()
    timeline_df = spans_df[spans_df["trace_id"].isin(recent_ids)].copy()

    # Color mapping: confidence → status label
    def _status(conf: int) -> str:
        if conf >= 3:
            return "ok"
        if conf == 2:
            return "warning"
        return "failed"

    timeline_df["status_label"] = timeline_df["confidence"].apply(_status)
    timeline_df["label"] = (
        timeline_df["trace_id"].str[:8]
        + " / "
        + timeline_df["step"]
    )

    # Streamlit bar_chart works best with a simple pivot
    pivot = (
        timeline_df.groupby("step")["latency_ms"]
        .mean()
        .reset_index()
        .rename(columns={"latency_ms": "avg_latency_ms"})
    )
    st.bar_chart(pivot.set_index("step")["avg_latency_ms"])
    st.caption("Average latency per step across the 10 most recent traces (ms).")

# ---------------------------------------------------------------------------
# Slowest steps table
# ---------------------------------------------------------------------------
st.markdown("---")
st.subheader("Slowest Steps (top 5 by average duration)")
slowest = get_slowest_steps(5)
if slowest:
    st.dataframe(pd.DataFrame(slowest), use_container_width=True)
else:
    st.caption("No metrics span data yet.")

# ---------------------------------------------------------------------------
# Throughput trend
# ---------------------------------------------------------------------------
throughput = get_throughput_by_hour()
if len(throughput) > 1:
    st.markdown("---")
    st.subheader("Hourly Throughput")
    tdf = pd.DataFrame(throughput).set_index("hour")
    st.line_chart(tdf[["total", "failures"]])

# ---------------------------------------------------------------------------
# Drill-down: select a single trace
# ---------------------------------------------------------------------------
st.markdown("---")
st.subheader("Trace Drill-Down")

selected_id = st.selectbox(
    "Select a trace to inspect",
    options=traces_df["trace_id"].tolist(),
    format_func=lambda tid: f"{STATUS_COLOR.get(traces_df.loc[traces_df['trace_id']==tid, 'status'].values[0], '⚪')} {tid}",
)

if selected_id:
    trace = get_trace(selected_id)
    st.markdown(
        f"**Trace `{selected_id}`** — "
        f"{STATUS_COLOR.get(trace['status'], '⚪')} **{trace['status'].upper()}**"
    )

    # Span cards
    span_cols = st.columns(len(trace["spans"]))
    for col, span in zip(span_cols, trace["spans"]):
        conf = span["confidence"]
        icon = "🟢" if conf >= 3 else ("🟡" if conf == 2 else "🔴")
        col.metric(
            f"{icon} {span['name']}",
            f"conf = {conf}",
            f"{span['latency_ms']:.0f} ms",
        )

    with st.expander("Span Details", expanded=False):
        for span in trace["spans"]:
            conf = span["confidence"]
            icon = "🟢" if conf >= 3 else ("🟡" if conf == 2 else "🔴")
            st.markdown(f"#### {icon} {span['name']}  (confidence: {conf})")
            col_a, col_b = st.columns(2)
            col_a.text_area(
                "Input", span["input"], height=120,
                key=f"inp_{selected_id}_{span['name']}"
            )
            col_b.text_area(
                "Output", span["output"], height=120,
                key=f"out_{selected_id}_{span['name']}"
            )
            if span.get("error"):
                st.error(f"Error: {span['error']}")

    # Root cause button
    if st.button("Diagnose Root Cause", key=f"diag_{selected_id}"):
        with st.spinner("Analyzing trace with GPT-4o-mini..."):
            diag = diagnose(selected_id)
        if diag.get("root_cause_step"):
            st.error(
                f"**Root cause:** `{diag['root_cause_step']}` — "
                f"{diag.get('failure_type', 'unknown failure type')}"
            )
            st.write(diag.get("explanation", ""))
            if diag.get("evidence"):
                st.code(diag["evidence"], language="text")
        else:
            st.success(diag.get("explanation", "Pipeline appears healthy."))
