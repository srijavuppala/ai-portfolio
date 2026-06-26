"""
Streamlit arbitration dashboard.

Run:
    streamlit run src/dashboard.py
"""
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent))

DB = Path(__file__).parent.parent / "arbitrations.db"

st.set_page_config(
    page_title="LLM Output Arbitration",
    page_icon="⚖️",
    layout="wide",
)
st.title("LLM Output Arbitration System")

# ---------------------------------------------------------------------------
# Sidebar — live test panel
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Run Arbitration")
    question = st.text_area(
        "Question",
        value="What is the capital of France?",
        height=80,
    )
    answer = st.text_area(
        "LLM Output to Evaluate",
        value="The capital of France is Berlin, a historic city known for its culture.",
        height=120,
    )
    run_btn = st.button("Arbitrate", type="primary", use_container_width=True)

if run_btn:
    from arbitrator import arbitrate
    from history import save_arbitration

    with st.spinner("Running 3 critics in parallel..."):
        result = arbitrate(question, answer)
        result["question"] = question
        result["output"]   = answer
        save_arbitration(result)

    STATUS_COLOR = {"APPROVED": "success", "REVIEW": "warning", "REJECTED": "error"}
    verdict_fn = getattr(st, STATUS_COLOR.get(result["status"], "info"))
    verdict_fn(
        f"Verdict: **{result['status']}**  |  Overall score: **{result['overall_score']} / 5**"
    )

    col1, col2, col3 = st.columns(3)
    scores = result.get("scores", {})
    col1.metric("Accuracy",     f"{scores.get('accuracy', '-')} / 5")
    col2.metric("Logic",        f"{scores.get('logic', '-')} / 5")
    col3.metric("Completeness", f"{scores.get('completeness', '-')} / 5")

    with st.expander("Critic Details", expanded=True):
        for cr in result.get("critiques", []):
            st.markdown(f"**{cr['dimension'].upper()}** — score: {cr['score']} / 5  (confidence: {cr['confidence']})")
            for issue in cr.get("issues", []):
                sev = issue.get("severity", "low")
                badge = {"high": "🔴", "medium": "🟡", "low": "🔵"}.get(sev, "•")
                st.write(f"{badge} `{issue.get('quote','')[:80]}` — {issue.get('problem','')}")

    st.markdown("---")

# ---------------------------------------------------------------------------
# Load history
# ---------------------------------------------------------------------------
from history import get_recent, get_score_trend, get_stats

stats = get_stats()

# ---------------------------------------------------------------------------
# Hero metrics row
# ---------------------------------------------------------------------------
m1, m2, m3, m4 = st.columns(4)
m1.metric("Total Arbitrations", stats["total"])
m2.metric("Avg Final Score",    f"{stats['avg_final_score']} / 5")
m3.metric("Consensus Rate",     f"{stats['consensus_rate']*100:.1f}%")

verdict_dist = stats.get("verdict_distribution", {})
approved = verdict_dist.get("APPROVED", 0)
m4.metric("Approved",           approved)

st.markdown("---")

# ---------------------------------------------------------------------------
# Score breakdown bar chart
# ---------------------------------------------------------------------------
left, right = st.columns(2)

with left:
    st.subheader("Score Breakdown by Dimension")
    dim_data = {
        "Dimension": ["Accuracy", "Logic", "Completeness"],
        "Avg Score": [
            stats["avg_accuracy_score"],
            stats["avg_logic_score"],
            stats["avg_completeness_score"],
        ],
    }
    dim_df = pd.DataFrame(dim_data).set_index("Dimension")
    st.bar_chart(dim_df["Avg Score"])

with right:
    st.subheader("Verdict Distribution")
    if verdict_dist:
        vd_df = pd.DataFrame(
            [{"Verdict": k, "Count": v} for k, v in verdict_dist.items()]
        ).set_index("Verdict")
        st.bar_chart(vd_df["Count"])
    else:
        st.caption("No arbitrations yet.")

# ---------------------------------------------------------------------------
# Trend chart
# ---------------------------------------------------------------------------
trend = get_score_trend(50)
if len(trend) > 1:
    st.markdown("---")
    st.subheader("Average Score Trend (last 50 arbitrations, by day)")
    trend_df = pd.DataFrame(trend).set_index("day")
    st.line_chart(trend_df["avg_score"])

# ---------------------------------------------------------------------------
# Recent arbitrations table
# ---------------------------------------------------------------------------
st.markdown("---")
st.subheader("Recent Arbitrations")

recent = get_recent(20)
if not recent:
    st.info("No arbitrations stored yet. Use the sidebar to run one.")
else:
    display_rows = []
    for r in recent:
        display_rows.append({
            "ID":         r["id"],
            "Time":       r["ts"][:19].replace("T", " "),
            "Verdict":    r["verdict"],
            "Score":      r["final_score"],
            "Acc":        r["accuracy_score"],
            "Logic":      r["logic_score"],
            "Comp":       r["completeness_score"],
            "Consensus":  "Yes" if r["consensus"] else "No",
            "Question":   r["question"][:60] + ("…" if len(r["question"]) > 60 else ""),
        })

    summary_df = pd.DataFrame(display_rows)
    st.dataframe(summary_df, use_container_width=True, height=320)

    # Expandable details
    st.subheader("Verdict Details")
    for r in recent[:5]:
        with st.expander(
            f"#{r['id']} — {r['verdict']}  ({r['final_score']}/5)  |  "
            f"{r['question'][:50]}",
            expanded=False,
        ):
            col_a, col_b = st.columns(2)
            col_a.text_area("Question",    r["question"], height=80,  key=f"q_{r['id']}")
            col_b.text_area("LLM Output",  r["output"],   height=80,  key=f"o_{r['id']}")
            st.markdown(
                f"**Final Score:** {r['final_score']} / 5  |  "
                f"Accuracy: {r['accuracy_score']}  |  "
                f"Logic: {r['logic_score']}  |  "
                f"Completeness: {r['completeness_score']}  |  "
                f"Consensus: {'Yes' if r['consensus'] else 'No'}"
            )
