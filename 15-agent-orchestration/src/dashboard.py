"""Streamlit agent orchestration UI."""
import streamlit as st, sqlite3, json
from pathlib import Path
import sys; sys.path.insert(0, str(Path(__file__).parent))

DB = Path(__file__).parent.parent / "tasks.db"
st.set_page_config("Agent Orchestration", "🤖", layout="wide")
st.title("🤖 Agent Orchestration System")

# Task submission
st.subheader("🎯 Submit a Task")
goal = st.text_area("Describe your goal", 
    "Research the top 3 LLM providers (OpenAI, Anthropic, Google), compare their pricing, and write a recommendation for a startup with a $500/month budget",
    height=80)

if st.button("🚀 Run Task"):
    with st.spinner("Agents working..."):
        from supervisor import run_task
        result = run_task(goal)
    st.success(f"✅ Completed in {result['duration_s']}s")
    
    with st.expander("📋 Subtask Results", expanded=True):
        for task_id, output in result["subtask_results"].items():
            st.markdown(f"**{task_id}:**")
            st.write(output[:500])
    
    st.subheader("📝 Final Output")
    st.markdown(result["final_output"])

# Task history
if DB.exists():
    st.subheader("📊 Task History")
    conn = sqlite3.connect(DB)
    import pandas as pd
    tasks = pd.read_sql("SELECT id,goal,status,created_at,completed_at FROM tasks ORDER BY rowid DESC LIMIT 10", conn)
    conn.close()
    if not tasks.empty:
        st.dataframe(tasks, use_container_width=True)
        selected = st.selectbox("Inspect task", tasks["id"].tolist())
        if selected:
            conn = sqlite3.connect(DB)
            subtasks = pd.read_sql(f"SELECT id,description,specialist,status FROM subtasks WHERE task_id='{selected}'", conn)
            conn.close()
            if not subtasks.empty:
                st.dataframe(subtasks, use_container_width=True)
