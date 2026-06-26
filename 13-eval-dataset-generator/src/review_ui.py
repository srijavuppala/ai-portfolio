"""Streamlit human review queue."""
import streamlit as st, sqlite3, json
from pathlib import Path

DB = Path(__file__).parent.parent / "eval_gen.db"
st.set_page_config("Eval Dataset Generator", "🏭", layout="wide")
st.title("🏭 Eval Dataset Generator — Review Queue")

if not DB.exists(): st.info("Run `python src/discoverer.py` first to generate candidates."); st.stop()

conn = sqlite3.connect(DB)
total = conn.execute("SELECT COUNT(*) FROM eval_cases").fetchone()[0]
pending = conn.execute("SELECT COUNT(*) FROM eval_cases WHERE status='pending'").fetchone()[0]
approved = conn.execute("SELECT COUNT(*) FROM eval_cases WHERE status='approved'").fetchone()[0]
cases = conn.execute("SELECT * FROM eval_cases WHERE status='pending' LIMIT 10").fetchall()
conn.close()

c1,c2,c3 = st.columns(3)
c1.metric("Total Cases", total); c2.metric("Pending Review", pending); c3.metric("Approved", approved)

if not cases:
    st.success("🎉 All cases reviewed!")
else:
    st.subheader("📋 Cases Awaiting Review")
    for case in cases:
        cid, src_id, prompt, expected, conf, failure_type, status, created, reviewed = case
        with st.expander(f"[{cid}] {prompt[:80]}... | confidence={conf:.2f} | type={failure_type or 'ok'}"):
            c1, c2 = st.columns(2)
            c1.text_area("Prompt", prompt, height=100, key=f"p_{cid}", disabled=True)
            new_expected = c2.text_area("Expected Output (edit if needed)", expected, height=100, key=f"e_{cid}")
            col1, col2 = st.columns(2)
            if col1.button("✅ Approve", key=f"approve_{cid}"):
                c = sqlite3.connect(DB)
                c.execute("UPDATE eval_cases SET status='approved', expected_output=?, human_reviewed=1 WHERE id=?", (new_expected, cid))
                c.commit(); c.close(); st.rerun()
            if col2.button("❌ Reject", key=f"reject_{cid}"):
                c = sqlite3.connect(DB)
                c.execute("UPDATE eval_cases SET status='rejected', human_reviewed=1 WHERE id=?", (cid,))
                c.commit(); c.close(); st.rerun()
