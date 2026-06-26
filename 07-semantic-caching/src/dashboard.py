"""Streamlit cache dashboard."""
import streamlit as st, sqlite3, pandas as pd
from pathlib import Path
import sys; sys.path.insert(0, str(Path(__file__).parent))
from cache import get_stats

DB = Path(__file__).parent.parent / "cache.db"
st.set_page_config("Semantic Cache", "⚡", layout="wide")
st.title("⚡ Semantic Cache Dashboard")

if DB.exists():
    stats = get_stats()
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Total Requests", stats["total_requests"])
    c2.metric("Cache Hits", stats["cache_hits"])
    c3.metric("Hit Rate", f"{stats['hit_rate']:.1%}")
    c4.metric("Avg Similarity", f"{stats['avg_hit_similarity']:.3f}")

    conn = sqlite3.connect(DB)
    df_stats = pd.read_sql("SELECT ts,cache_result,similarity FROM stats ORDER BY ts DESC", conn)
    df_entries = pd.read_sql("SELECT id,prompt,namespace,ts,hit_count FROM entries ORDER BY hit_count DESC LIMIT 20", conn)
    conn.close()

    st.subheader("📈 Hit Rate Over Time")
    if not df_stats.empty:
        df_stats["is_hit"] = df_stats["cache_result"]=="HIT"
        df_stats["rolling_hit_rate"] = df_stats["is_hit"].rolling(20,min_periods=1).mean()
        st.line_chart(df_stats.set_index("ts")["rolling_hit_rate"])

    st.subheader("🔥 Most-Hit Cache Entries")
    st.dataframe(df_entries[["prompt","namespace","hit_count","ts"]], use_container_width=True)
else:
    st.info("No cache data yet. Start the proxy and send requests.")
