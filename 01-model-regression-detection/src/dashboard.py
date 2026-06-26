"""Streamlit dashboard for eval results."""
import streamlit as st
import sqlite3, pandas as pd
from pathlib import Path

DB = Path(__file__).parent.parent / "eval_results.db"

st.set_page_config(page_title="LLM Eval Dashboard", page_icon="🧪", layout="wide")
st.title("🧪 LLM Regression Detection Dashboard")

if not DB.exists():
    st.info("No eval runs yet. Run `python src/eval_runner.py` first.")
    st.stop()

conn = sqlite3.connect(DB)
runs_df = pd.read_sql("SELECT * FROM runs ORDER BY timestamp DESC", conn)
cases_df = pd.read_sql("SELECT * FROM case_results", conn)
conn.close()

if runs_df.empty:
    st.info("No runs found.")
    st.stop()

# Summary metrics
latest = runs_df.iloc[0]
col1, col2, col3, col4 = st.columns(4)
col1.metric("Latest Pass Rate", f"{latest['pass_rate']:.1%}")
col2.metric("Total Runs", len(runs_df))
col3.metric("Avg Latency", f"{latest['avg_latency_ms']:.0f}ms")
col4.metric("Total Cost", f"${runs_df['total_cost_usd'].sum():.4f}")

st.subheader("📈 Pass Rate Over Time")
chart_data = runs_df[["timestamp","pass_rate","prompt_version"]].copy()
chart_data["timestamp"] = pd.to_datetime(chart_data["timestamp"])
st.line_chart(chart_data.set_index("timestamp")["pass_rate"])

st.subheader("📋 Run History")
st.dataframe(runs_df[["run_id","prompt_version","model","pass_rate","passed","total","avg_latency_ms","total_cost_usd","timestamp"]],
             use_container_width=True)

st.subheader("🔍 Case Results")
selected_run = st.selectbox("Select Run", runs_df["run_id"].tolist())
run_cases = cases_df[cases_df["run_id"] == selected_run].copy()
run_cases["✓"] = run_cases["passed"].apply(lambda x: "✅" if x else "❌")
st.dataframe(run_cases[["case_id","expected","actual","✓","confidence","latency_ms"]], use_container_width=True)
