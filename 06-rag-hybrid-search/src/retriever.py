"""Hybrid retrieval: dense (ChromaDB) + sparse (BM25) with RRF fusion."""
import os, json
from pathlib import Path
from openai import OpenAI
import chromadb
from ingest import get_bm25, embed
from dotenv import load_dotenv

load_dotenv()
oa = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
DB_PATH = Path(__file__).parent.parent / "chroma_db"
chroma = chromadb.PersistentClient(path=str(DB_PATH))
collection = chroma.get_or_create_collection("docs", metadata={"hnsw:space":"cosine"})

def rrf(dense_ids: list, sparse_ids: list, k=60) -> list[str]:
    """Reciprocal Rank Fusion."""
    scores = {}
    for rank, doc_id in enumerate(dense_ids):
        scores[doc_id] = scores.get(doc_id, 0) + 1/(k + rank + 1)
    for rank, doc_id in enumerate(sparse_ids):
        scores[doc_id] = scores.get(doc_id, 0) + 1/(k + rank + 1)
    return sorted(scores, key=lambda x: -scores[x])

def retrieve(query: str, top_k: int = 5) -> list[dict]:
    q_emb = embed([query])[0]
    # Dense search
    dense = collection.query(query_embeddings=[q_emb], n_results=top_k*2)
    dense_ids = dense["ids"][0]
    dense_docs = {id_: (doc, meta) for id_, doc, meta in
                  zip(dense["ids"][0], dense["documents"][0], dense["metadatas"][0])}
    # BM25 search
    bm25, corpus = get_bm25()
    if bm25 and corpus:
        scores = bm25.get_scores(query.lower().split())
        ranked = sorted(range(len(corpus)), key=lambda i: -scores[i])[:top_k*2]
        sparse_ids = [corpus[i]["id"] for i in ranked]
    else:
        sparse_ids = []
    # Fuse
    fused_ids = rrf(dense_ids, sparse_ids)[:top_k]
    results = []
    for id_ in fused_ids:
        if id_ in dense_docs:
            doc, meta = dense_docs[id_]
            results.append({"id": id_, "text": doc, "source": meta["source"]})
    return results
