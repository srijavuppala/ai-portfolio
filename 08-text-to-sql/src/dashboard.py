"""Streamlit SQL interface."""
import streamlit as st, sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

st.set_page_config("Text-to-SQL", "🗄️", layout="wide")
st.title("🗄️ Text-to-SQL with Guardrails")

import pandas as pd

question = st.text_input("Ask a question about your data", "Show me the top 3 customers by total purchases")

if st.button("Run Query"):
    with st.spinner("Generating SQL..."):
        from sql_gen import execute
        result = execute(question)

    if result.get("blocked"):
        st.error(f"🚫 **Blocked:** {result['reason']}")
        st.code(result.get("sql",""), language="sql")
    elif result.get("error"):
        st.error(f"❌ SQL Error: {result['error']}")
        st.code(result.get("sql",""), language="sql")
    else:
        col1, col2 = st.columns([3,1])
        with col1:
            st.code(result["sql"], language="sql")
        with col2:
            conf = result["confidence"]
            color = "green" if conf > 0.7 else "orange" if conf > 0.4 else "red"
            st.metric("Confidence", f"{conf:.0%}")
            st.metric("Rows Returned", result["row_count"])
        if result["rows"]:
            st.dataframe(pd.DataFrame(result["rows"]), use_container_width=True)
        else:
            st.info("No rows returned.")
