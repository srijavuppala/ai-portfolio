"""Streamlit A/B testing dashboard."""
import streamlit as st
import sqlite3
import pandas as pd
import math
from pathlib import Path
from datetime import datetime

DB = Path(__file__).parent.parent / "prompts.db"

st.set_page_config(page_title="Prompt A/B Dashboard", page_icon="🧪", layout="wide")
st.title("Prompt A/B Testing Dashboard")

if not DB.exists():
    st.info("No database found. Start the API server and create experiments first.")
    st.stop()


def get_conn():
    return sqlite3.connect(DB)


# ── Active experiments ──────────────────────────────────────────────────────
def load_experiments() -> pd.DataFrame:
    conn = get_conn()
    df = pd.read_sql(
        "SELECT id, name, variants, weights, status, created_at, winner FROM experiments ORDER BY created_at DESC",
        conn,
    )
    conn.close()
    return df


def load_observations(experiment_id: str) -> pd.DataFrame:
    conn = get_conn()
    df = pd.read_sql(
        "SELECT variant, score, latency_ms, ts FROM observations WHERE experiment_id=? ORDER BY ts",
        conn,
        params=(experiment_id,),
    )
    conn.close()
    return df


def compute_stats(obs: pd.DataFrame) -> dict:
    """Per-variant statistics with confidence intervals."""
    stats = {}
    for variant, grp in obs.groupby("variant"):
        n = len(grp)
        mean = grp["score"].mean()
        std = grp["score"].std() if n > 1 else 0.0
        # 95% CI via normal approximation
        margin = 1.96 * std / math.sqrt(n) if n > 0 else 0.0
        stats[variant] = {
            "n": n,
            "mean": round(mean, 4),
            "std": round(std, 4),
            "ci_low": round(max(0.0, mean - margin), 4),
            "ci_high": round(min(1.0, mean + margin), 4),
        }
    return stats


def run_z_test(stats: dict) -> dict:
    """Two-proportion z-test."""
    if len(stats) < 2:
        return {}
    variants = list(stats.keys())
    a, b = stats[variants[0]], stats[variants[1]]
    if a["n"] < 5 or b["n"] < 5:
        return {"z_score": None, "p_value": None, "significant": False}
    pooled_p = (a["mean"] * a["n"] + b["mean"] * b["n"]) / (a["n"] + b["n"])
    se = math.sqrt(pooled_p * (1 - pooled_p) * (1 / a["n"] + 1 / b["n"]))
    z = abs(a["mean"] - b["mean"]) / se if se > 0 else 0.0
    # Approximate two-tailed p-value from z
    import math as _m
    p = 2 * (1 - 0.5 * (1 + _m.erf(z / _m.sqrt(2))))
    return {
        "z_score": round(z, 3),
        "p_value": round(p, 4),
        "significant": p < 0.05,
        "winner": variants[0] if a["mean"] > b["mean"] else variants[1],
        "variants": variants,
    }


def pause_variant(experiment_id: str, loser: str):
    conn = get_conn()
    # Record winner, pause experiment
    conn.execute(
        "UPDATE experiments SET status='paused' WHERE id=?",
        (experiment_id,),
    )
    conn.commit()
    conn.close()


# ── Sidebar: refresh ────────────────────────────────────────────────────────
with st.sidebar:
    st.header("Controls")
    auto_refresh = st.checkbox("Auto-refresh (10s)", value=False)
    if auto_refresh:
        import time
        time.sleep(10)
        st.rerun()
    st.markdown("---")
    st.caption(f"Last updated: {datetime.now().strftime('%H:%M:%S')}")

# ── Experiments table ───────────────────────────────────────────────────────
experiments = load_experiments()

if experiments.empty:
    st.info("No experiments found. POST to /experiments to create one.")
    st.stop()

st.subheader("Active Experiments")
status_colors = {"running": "green", "paused": "orange", "complete": "blue"}
cols_header = st.columns([3, 2, 2, 2, 2])
cols_header[0].markdown("**Name**")
cols_header[1].markdown("**Status**")
cols_header[2].markdown("**Variants**")
cols_header[3].markdown("**Created**")
cols_header[4].markdown("**Winner**")

for _, exp in experiments.iterrows():
    c1, c2, c3, c4, c5 = st.columns([3, 2, 2, 2, 2])
    c1.write(exp["name"])
    color = status_colors.get(exp["status"], "gray")
    c2.markdown(f":{color}[{exp['status']}]")
    c3.write(exp["variants"])
    c4.write(exp["created_at"][:10])
    c5.write(exp["winner"] or "—")

st.markdown("---")

# ── Per-experiment detail ───────────────────────────────────────────────────
selected_name = st.selectbox(
    "Select experiment to inspect",
    options=experiments["name"].tolist(),
)
selected = experiments[experiments["name"] == selected_name].iloc[0]
exp_id = selected["id"]

obs = load_observations(exp_id)

if obs.empty:
    st.info("No observations recorded yet for this experiment.")
    st.stop()

stats = compute_stats(obs)
z_result = run_z_test(stats)

# Significance banner
if z_result.get("significant"):
    st.success(
        f"95% statistical significance reached — "
        f"winner: **{z_result['winner']}** "
        f"(z={z_result['z_score']}, p={z_result['p_value']})"
    )
elif z_result.get("z_score") is not None:
    st.info(
        f"Not yet significant — z={z_result['z_score']}, p={z_result['p_value']} "
        f"(need p < 0.05)"
    )

# Metrics row
metric_cols = st.columns(len(stats))
for col, (variant, s) in zip(metric_cols, stats.items()):
    col.metric(
        label=f"Variant: {variant}",
        value=f"{s['mean']:.3f}",
        delta=f"n={s['n']}",
    )

# Z-score / p-value display
if z_result:
    st.markdown("**Statistical Test**")
    zt_cols = st.columns(3)
    zt_cols[0].metric("Z-Score", z_result.get("z_score", "—"))
    zt_cols[1].metric("P-Value", z_result.get("p_value", "—"))
    zt_cols[2].metric("Significant", "Yes" if z_result.get("significant") else "No")

# Conversion rate over time
st.subheader("Score Over Time")
obs["ts"] = pd.to_datetime(obs["ts"])
obs_sorted = obs.sort_values("ts")

# Rolling mean per variant
chart_data = {}
for variant, grp in obs_sorted.groupby("variant"):
    grp = grp.set_index("ts")
    chart_data[variant] = grp["score"].resample("1min").mean().ffill()

if chart_data:
    chart_df = pd.DataFrame(chart_data).dropna(how="all")
    st.line_chart(chart_df)

# Confidence interval bar chart
st.subheader("Confidence Intervals (95%)")
ci_data = pd.DataFrame(
    [
        {"variant": v, "mean": s["mean"], "ci_low": s["ci_low"], "ci_high": s["ci_high"]}
        for v, s in stats.items()
    ]
).set_index("variant")
st.bar_chart(ci_data["mean"])
st.caption("Error bounds: " + ", ".join(f"{v}: [{s['ci_low']}, {s['ci_high']}]" for v, s in stats.items()))

# Declare winner
if selected["status"] == "running" and z_result.get("significant"):
    st.markdown("---")
    st.subheader("Declare Winner")
    loser = [v for v in z_result.get("variants", []) if v != z_result["winner"]]
    loser_name = loser[0] if loser else "—"
    st.write(
        f"Winner: **{z_result['winner']}** | Loser to pause: **{loser_name}**"
    )
    if st.button("Declare Winner & Pause Loser", type="primary"):
        pause_variant(exp_id, loser_name)
        st.success(f"Experiment paused. Winner declared: {z_result['winner']}")
        st.rerun()

# Latency comparison
st.subheader("Latency by Variant (ms)")
lat_data = obs.groupby("variant")["latency_ms"].mean().round(1)
st.bar_chart(lat_data)
