"""Streamlit RAG explorer dashboard.

Panels
------
1. Search — query box -> retrieved chunks with dense / BM25 / RRF scores,
   side-by-side dense-only vs hybrid results, cited answer.
2. RAGAS Eval — run evaluations and view historical scores.
3. Index Stats — document count, collection metadata, ingest new docs.
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import streamlit as st

# Make src/ importable when launched from the project root
sys.path.insert(0, str(Path(__file__).parent))

st.set_page_config(
    page_title="RAG Hybrid Search",
    page_icon="🔍",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Sidebar navigation
# ---------------------------------------------------------------------------
st.sidebar.title("RAG Explorer")
page = st.sidebar.radio(
    "Navigate",
    ["Search & Answer", "RAGAS Evaluation", "Index Stats"],
    index=0,
)

# ---------------------------------------------------------------------------
# Lazy imports
# ---------------------------------------------------------------------------

@st.cache_resource(show_spinner=False)
def _load_collection():
    import chromadb
    db_path = Path(__file__).parent.parent / "chroma_db"
    chroma = chromadb.PersistentClient(path=str(db_path))
    return chroma.get_or_create_collection("docs", metadata={"hnsw:space": "cosine"})


@st.cache_resource(show_spinner=False)
def _load_bm25():
    from ingest import get_bm25
    return get_bm25()


# ---------------------------------------------------------------------------
# Page: Search & Answer
# ---------------------------------------------------------------------------

if page == "Search & Answer":
    st.title("🔍 Hybrid RAG Search")

    col_search, col_opts = st.columns([4, 1])
    with col_search:
        question = st.text_input(
            "Question",
            "How do I install the package?",
            placeholder="Ask anything about your ingested documents...",
        )
    with col_opts:
        top_k = st.number_input("Top-K chunks", min_value=1, max_value=20, value=5)
        use_citations = st.checkbox("Cited answer", value=True)

    run = st.button("Search", type="primary", use_container_width=True)

    if run and question:
        # Dense-only retrieval
        with st.spinner("Running dense retrieval..."):
            try:
                from ingest import embed
                collection = _load_collection()
                q_emb = embed([question])[0]
                dense_result = collection.query(
                    query_embeddings=[q_emb],
                    n_results=int(top_k),
                    include=["documents", "metadatas", "distances"],
                )
                dense_ids = dense_result["ids"][0]
                dense_docs = dense_result["documents"][0]
                dense_metas = dense_result["metadatas"][0]
                dense_dists = dense_result["distances"][0]
                dense_items = [
                    {
                        "id": dense_ids[i],
                        "text": dense_docs[i],
                        "source": dense_metas[i].get("source", "?"),
                        "dense_score": round(1 - dense_dists[i], 4),
                        "bm25_score": None,
                        "rrf_score": None,
                    }
                    for i in range(len(dense_ids))
                ]
                dense_ok = True
            except Exception as exc:
                st.error(f"Dense retrieval failed: {exc}")
                dense_items = []
                dense_ok = False

        # Hybrid retrieval (BM25 + RRF)
        with st.spinner("Running hybrid retrieval..."):
            try:
                from retriever import rrf
                from ingest import embed as _embed, get_bm25

                q_emb2 = _embed([question])[0]
                collection2 = _load_collection()
                dr = collection2.query(
                    query_embeddings=[q_emb2],
                    n_results=int(top_k) * 2,
                    include=["documents", "metadatas", "distances"],
                )
                d_ids = dr["ids"][0]
                d_doc_map = {
                    id_: (doc, meta, 1 - dist)
                    for id_, doc, meta, dist in zip(
                        dr["ids"][0], dr["documents"][0],
                        dr["metadatas"][0], dr["distances"][0],
                    )
                }

                bm25, corpus = get_bm25()
                if bm25 and corpus:
                    scores = bm25.get_scores(question.lower().split())
                    ranked = sorted(range(len(corpus)), key=lambda i: -scores[i])[: int(top_k) * 2]
                    sparse_ids = [corpus[i]["id"] for i in ranked]
                    sparse_score_map = {corpus[i]["id"]: float(scores[i]) for i in ranked}
                else:
                    sparse_ids = []
                    sparse_score_map = {}

                fused_ids = rrf(d_ids, sparse_ids)[: int(top_k)]
                hybrid_items = []
                for fid in fused_ids:
                    if fid in d_doc_map:
                        doc, meta, dscore = d_doc_map[fid]
                        bm25_s = sparse_score_map.get(fid, 0.0)
                        d_rank = d_ids.index(fid) if fid in d_ids else 999
                        s_rank = sparse_ids.index(fid) if fid in sparse_ids else 999
                        rrf_s = 1 / (60 + d_rank + 1) + (1 / (60 + s_rank + 1) if s_rank < 999 else 0)
                        hybrid_items.append({
                            "id": fid,
                            "text": doc,
                            "source": meta.get("source", "?"),
                            "dense_score": round(dscore, 4),
                            "bm25_score": round(bm25_s, 4),
                            "rrf_score": round(rrf_s, 6),
                        })
                hybrid_ok = True
            except Exception as exc:
                st.error(f"Hybrid retrieval failed: {exc}")
                hybrid_items = []
                hybrid_ok = False

        # Side-by-side chunk comparison
        st.subheader("Retrieved Chunks")
        col_dense, col_hybrid = st.columns(2)

        with col_dense:
            st.markdown("**Dense-only Results**")
            for item in dense_items:
                with st.expander(f"{item['source']} — dense {item['dense_score']:.3f}"):
                    st.caption(f"ID: `{item['id']}`")
                    st.write(item["text"][:400])

        with col_hybrid:
            st.markdown("**Hybrid (Dense + BM25 + RRF) Results**")
            for item in hybrid_items:
                rrf_disp = f"  RRF {item['rrf_score']:.5f}" if item["rrf_score"] else ""
                bm25_disp = f"  BM25 {item['bm25_score']:.2f}" if item["bm25_score"] else ""
                header = f"{item['source']} — dense {item['dense_score']:.3f}{bm25_disp}{rrf_disp}"
                with st.expander(header):
                    st.caption(f"ID: `{item['id']}`")
                    st.write(item["text"][:400])

        # Generate answer
        if hybrid_items or dense_items:
            st.divider()
            st.subheader("Generated Answer")
            with st.spinner("Generating answer..."):
                try:
                    if use_citations:
                        from citation_extractor import generate_with_citations
                        docs_for_gen = hybrid_items if hybrid_items else dense_items
                        cited = generate_with_citations(question, docs_for_gen)
                        st.markdown(cited.text)

                        if cited.citations:
                            st.markdown("**Citations**")
                            for label, meta in cited.citations.items():
                                st.markdown(
                                    f"- **{label}** -> `{meta['source']}` -- _{meta['snippet'][:100]}..._"
                                )

                        if not cited.is_valid:
                            with st.expander("Citation warnings"):
                                for w in cited.validation_warnings:
                                    st.warning(w)
                    else:
                        from rag import answer as rag_answer
                        result = rag_answer(question, top_k=int(top_k))
                        st.metric("Confidence", f"{result.get('confidence', 0):.0%}")
                        st.markdown(result["answer"])
                        st.caption(f"Sources: {', '.join(result.get('sources', []))}")
                except Exception as exc:
                    st.error(f"Answer generation failed: {exc}")

# ---------------------------------------------------------------------------
# Page: RAGAS Evaluation
# ---------------------------------------------------------------------------

elif page == "RAGAS Evaluation":
    st.title("📊 RAGAS Evaluation")

    DB_PATH = Path(__file__).parent.parent / "eval_results.db"

    with st.expander("Run a new evaluation", expanded=not DB_PATH.exists()):
        st.info(
            "Enter one question and ground-truth answer per line. "
            "The evaluator will retrieve context, generate an answer, and score it."
        )
        qs_raw = st.text_area(
            "Questions (one per line)",
            "How do I install the package?\nWhat configuration options are available?",
            height=100,
        )
        gt_raw = st.text_area(
            "Ground-truth answers (one per line, matching order above)",
            "Use pip install.\nYou can configure chunk size and similarity threshold.",
            height=100,
        )
        eval_top_k = st.number_input("Retrieval top-K", min_value=1, max_value=10, value=4)

        if st.button("Run Evaluation", type="primary"):
            questions = [q.strip() for q in qs_raw.strip().splitlines() if q.strip()]
            ground_truths = [a.strip() for a in gt_raw.strip().splitlines() if a.strip()]
            if len(questions) != len(ground_truths):
                st.error("Number of questions and ground-truth answers must match.")
            elif not questions:
                st.error("Enter at least one question.")
            else:
                with st.spinner(f"Evaluating {len(questions)} question(s)..."):
                    try:
                        from evaluator import evaluate_retrieval
                        summary = evaluate_retrieval(
                            questions, ground_truths, top_k=int(eval_top_k)
                        )
                        st.success(f"Evaluation complete -- Run ID #{summary.run_id}")
                        m1, m2, m3, m4 = st.columns(4)
                        m1.metric("Context Precision", f"{summary.avg_context_precision:.0%}")
                        m2.metric("Answer Faithfulness", f"{summary.avg_answer_faithfulness:.0%}")
                        m3.metric("Answer Relevancy", f"{summary.avg_answer_relevancy:.0%}")
                        m4.metric("Overall", f"{summary.avg_overall:.0%}")
                    except Exception as exc:
                        st.error(f"Evaluation failed: {exc}")

    if DB_PATH.exists():
        st.subheader("Historical Evaluation Runs")
        try:
            import pandas as pd
            conn = sqlite3.connect(DB_PATH)
            runs_df = pd.read_sql(
                "SELECT * FROM eval_runs ORDER BY run_ts DESC LIMIT 20", conn
            )
            conn.close()
            if not runs_df.empty:
                st.dataframe(runs_df, use_container_width=True)

                selected_run = st.selectbox(
                    "Inspect run",
                    options=runs_df["id"].tolist(),
                    format_func=lambda x: f"Run #{x}",
                )
                if selected_run:
                    conn2 = sqlite3.connect(DB_PATH)
                    detail_df = pd.read_sql(
                        "SELECT question, context_precision, answer_faithfulness, "
                        "answer_relevancy, overall_score, judge_reasoning "
                        "FROM eval_results WHERE run_id=?",
                        conn2,
                        params=(selected_run,),
                    )
                    conn2.close()
                    st.dataframe(detail_df, use_container_width=True)
            else:
                st.info("No evaluation runs found yet.")
        except Exception as exc:
            st.warning(f"Could not load history: {exc}")
    else:
        st.info("No evaluation history yet. Run an evaluation above.")

# ---------------------------------------------------------------------------
# Page: Index Stats
# ---------------------------------------------------------------------------

elif page == "Index Stats":
    st.title("📁 Index Statistics")

    try:
        collection = _load_collection()
        count = collection.count()
        bm25, corpus = _load_bm25()

        c1, c2 = st.columns(2)
        c1.metric("Chunks in ChromaDB", count)
        c2.metric("Chunks in BM25 index", len(corpus) if corpus else 0)

        if corpus:
            st.subheader("Ingested Sources")
            import pandas as pd
            sources: dict[str, int] = {}
            for doc in corpus:
                src = doc.get("source", "unknown")
                sources[src] = sources.get(src, 0) + 1
            src_df = pd.DataFrame(
                [{"source": k, "chunks": v} for k, v in sources.items()]
            ).sort_values("chunks", ascending=False)
            st.dataframe(src_df, use_container_width=True)

        st.subheader("Ingest a New Document")
        uploaded = st.file_uploader("Upload .md or .txt file", type=["md", "txt"])
        if uploaded and st.button("Ingest Document"):
            import tempfile
            import os
            from ingest import ingest
            with tempfile.NamedTemporaryFile(delete=False, suffix=".md") as tmp:
                tmp.write(uploaded.read())
                tmp_path = tmp.name
            with st.spinner("Ingesting..."):
                ingest(tmp_path, source_name=uploaded.name)
                os.unlink(tmp_path)
            st.success(f"Ingested {uploaded.name} -- refresh to see updated stats.")
            st.cache_resource.clear()

    except Exception as exc:
        st.error(f"Could not load index: {exc}")
        st.info(
            "Make sure you have ingested at least one document first.\n\n"
            "```\npython src/ingest.py docs/my_doc.md\n```"
        )
