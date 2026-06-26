"""Streamlit trace explorer."""
import streamlit as st, sqlite3, pandas as pd, json
from pathlib import Path
import sys; sys.path.insert(0, str(Path(__file__).parent))
from analyzer import get_trace, diagnose

DB = Path(__file__).parent.parent / "traces.db"
st.set_page_config("Failure Forensics", "🔬", layout="wide")
st.title("🔬 Failure Forensics — AI Pipeline Trace Explorer")

if not DB.exists(): st.info("Run the pipeline first: `python src/run_demo.py`"); st.stop()

conn = sqlite3.connect(DB)
traces = pd.read_sql("SELECT * FROM traces ORDER BY timestamp DESC", conn); conn.close()

if traces.empty: st.info("No traces yet."); st.stop()

STATUS_COLOR = {"success":"🟢","degraded":"🟡","failure":"🔴","pending":"⚪"}
traces["icon"] = traces["status"].map(STATUS_COLOR)
st.dataframe(traces[["icon","trace_id","status","timestamp"]].rename(columns={"icon":""}), use_container_width=True)

selected = st.selectbox("Select trace to inspect", traces["trace_id"].tolist())
if selected:
    trace = get_trace(selected)
    st.subheader(f"Trace `{selected}` — {STATUS_COLOR.get(trace['status'],'')} {trace['status'].upper()}")

    cols = st.columns(len(trace["spans"]))
    for col, span in zip(cols, trace["spans"]):
        color = "🟢" if span["confidence"] >= 3 else ("🟡" if span["confidence"] == 2 else "🔴")
        col.metric(f"{color} {span['name']}", f"conf={span['confidence']}", f"{span['latency_ms']:.0f}ms")

    with st.expander("📝 Span Details"):
        for span in trace["spans"]:
            st.markdown(f"**{span['name']}** (confidence: {span['confidence']})")
            c1, c2 = st.columns(2)
            c1.text_area("Input", span["input"], height=100, key=f"i_{span['name']}")
            c2.text_area("Output", span["output"], height=100, key=f"o_{span['name']}")

    if st.button("🔍 Diagnose Root Cause"):
        with st.spinner("Analyzing..."):
            diag = diagnose(selected)
        if diag.get("root_cause_step"):
            st.error(f"**Root cause:** {diag['root_cause_step']} — {diag['failure_type']}")
            st.write(diag.get("explanation",""))
            st.code(diag.get("evidence",""), language="text")
        else:
            st.success(diag.get("explanation","Pipeline appears healthy"))
