"""Streamlit cost autopilot dashboard — rich view of routing, savings, and quality."""
import sqlite3
import pandas as pd
import streamlit as st
from pathlib import Path

DB = Path(__file__).parent.parent / "router.db"

st.set_page_config(
    page_title="LLM Cost Autopilot",
    page_icon="💸",
    layout="wide",
)

# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("💸 Cost Autopilot")
    st.markdown("Routes LLM requests to the cheapest capable model automatically.")
    st.divider()
    st.caption("Refresh to update metrics.")

# ── Load data ────────────────────────────────────────────────────────────────
if not DB.exists():
    st.info("No data yet. Start the API (`python src/main.py`) and send some requests.")
    st.stop()

conn = sqlite3.connect(DB)
df = pd.read_sql("SELECT * FROM requests ORDER BY id ASC", conn)

# Load escalations if table exists
try:
    esc_df = pd.read_sql("SELECT * FROM escalations ORDER BY id DESC", conn)
except Exception:
    esc_df = pd.DataFrame()

conn.close()

if df.empty:
    st.info("No requests logged yet.")
    st.stop()

# ── Computed columns ─────────────────────────────────────────────────────────
df["baseline_cost"] = (df["in_tok"] + df["out_tok"]) * 5e-6   # cost if always GPT-4o
df["saved"] = df["baseline_cost"] - df["cost_usd"]
df["ts"] = pd.to_datetime(df["ts"])
df["cumulative_cost"]     = df["cost_usd"].cumsum()
df["cumulative_baseline"] = df["baseline_cost"].cumsum()
df["cumulative_saved"]    = df["saved"].cumsum()

total_cost     = df["cost_usd"].sum()
baseline_cost  = df["baseline_cost"].sum()
savings_usd    = baseline_cost - total_cost
savings_pct    = savings_usd / baseline_cost * 100 if baseline_cost else 0
avg_quality    = df["quality_score"].dropna().mean()
escalation_cnt = df["escalated"].sum()
escalation_pct = escalation_cnt / len(df) * 100

# ── Hero metrics ─────────────────────────────────────────────────────────────
st.title("💸 LLM Cost Autopilot Dashboard")
st.caption(f"{len(df):,} total requests logged")

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Total Requests", f"{len(df):,}")
col2.metric("Actual Cost", f"${total_cost:.4f}")
col3.metric("All-GPT-4o Cost", f"${baseline_cost:.4f}")
col4.metric("💰 Savings", f"${savings_usd:.4f}", delta=f"{savings_pct:.1f}% cheaper")
col5.metric(
    "Avg Quality Score",
    f"{avg_quality:.2f}/5" if not pd.isna(avg_quality) else "—",
    delta=f"{escalation_pct:.1f}% escalated" if escalation_cnt else None,
    delta_color="inverse",
)

st.divider()

# ── Row 1: Cumulative cost & routing distribution ─────────────────────────────
col_a, col_b = st.columns([2, 1])

with col_a:
    st.subheader("📈 Cumulative Cost vs Baseline")
    cost_chart = df[["cumulative_cost", "cumulative_baseline"]].rename(columns={
        "cumulative_cost": "Actual (routed)",
        "cumulative_baseline": "Baseline (all GPT-4o)",
    })
    st.line_chart(cost_chart)

with col_b:
    st.subheader("🔀 Routing Distribution")
    tier_counts = df["tier"].value_counts().reset_index()
    tier_counts.columns = ["tier", "count"]
    st.bar_chart(tier_counts.set_index("tier"))
    st.caption("simple → cheap model · moderate → mid · complex → GPT-4o")

# ── Row 2: Quality & escalation ───────────────────────────────────────────────
col_c, col_d = st.columns([1, 1])

with col_c:
    st.subheader("🧑‍⚖️ Quality Scores Over Time")
    scored = df[df["quality_score"].notna()][["ts", "quality_score", "tier"]].copy()
    if not scored.empty:
        scored = scored.set_index("ts")
        st.line_chart(scored["quality_score"], height=220)
        avg_by_tier = df.groupby("tier")["quality_score"].mean().round(2)
        st.caption("Avg quality by tier: " + " | ".join(
            f"{t}: {s:.2f}" for t, s in avg_by_tier.items()
        ))
    else:
        st.info("Quality scores will appear after the background verifier runs.")

with col_d:
    st.subheader("⚡ Cost per Request by Tier")
    tier_cost = df.groupby("tier").agg(
        avg_cost=("cost_usd", "mean"),
        avg_baseline=("baseline_cost", "mean"),
        count=("id", "count"),
    ).round(6)
    st.dataframe(tier_cost, use_container_width=True)

    if not esc_df.empty:
        st.subheader("🚨 Recent Escalations")
        st.dataframe(
            esc_df[["ts", "from_tier", "to_tier", "quality_score", "issue"]].head(10),
            use_container_width=True
        )

# ── Row 3: Savings waterfall by model ────────────────────────────────────────
st.subheader("💵 Savings Breakdown by Model")
model_summary = df.groupby("model").agg(
    requests=("id", "count"),
    actual_cost=("cost_usd", "sum"),
    baseline_cost=("baseline_cost", "sum"),
    avg_latency_ms=("latency_ms", "mean"),
    avg_quality=("quality_score", "mean"),
).round(6)
model_summary["saved_usd"] = (model_summary["baseline_cost"] - model_summary["actual_cost"]).round(6)
model_summary["saved_pct"] = (
    model_summary["saved_usd"] / model_summary["baseline_cost"] * 100
).round(1)
st.dataframe(model_summary, use_container_width=True)

# ── Row 4: Full request log ───────────────────────────────────────────────────
with st.expander("📋 Full Request Log", expanded=False):
    display_df = df[[
        "ts", "tier", "model", "in_tok", "out_tok",
        "latency_ms", "cost_usd", "quality_score", "escalated"
    ]].sort_values("ts", ascending=False)
    st.dataframe(display_df.head(200), use_container_width=True)

# ── Footer ────────────────────────────────────────────────────────────────────
st.divider()
st.caption("LLM Cost Autopilot · Project 02 · AI Engineering Portfolio")
