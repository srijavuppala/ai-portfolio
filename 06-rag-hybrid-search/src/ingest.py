"""Ingestion: load docs → chunk → embed → store in ChromaDB + BM25."""
import os, json
from pathlib import Path
import chromadb
from openai import OpenAI
from rank_bm25 import BM25Okapi
from dotenv import load_dotenv

load_dotenv()
oa = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
DB_PATH = Path(__file__).parent.parent / "chroma_db"
BM25_PATH = Path(__file__).parent.parent / "bm25_index.json"

chroma = chromadb.PersistentClient(path=str(DB_PATH))
collection = chroma.get_or_create_collection("docs", metadata={"hnsw:space":"cosine"})

def chunk(text: str, size=400, overlap=60) -> list[str]:
    words = text.split()
    return [" ".join(words[i:i+size]) for i in range(0, len(words), size-overlap)]

def embed(texts: list[str]) -> list[list[float]]:
    r = oa.embeddings.create(model="text-embedding-3-small", input=texts)
    return [e.embedding for e in r.data]

def ingest(path: str, source_name: str = None):
    text = Path(path).read_text()
    chunks = chunk(text)
    if not chunks: return
    embeddings = embed(chunks)
    ids = [f"{source_name or path}_{i}" for i in range(len(chunks))]
    metas = [{"source": source_name or path, "chunk_idx": i} for i in range(len(chunks))]
    collection.upsert(documents=chunks, embeddings=embeddings, ids=ids, metadatas=metas)
    # Save chunks for BM25
    existing = json.loads(BM25_PATH.read_text()) if BM25_PATH.exists() else []
    existing.extend([{"id": ids[i], "text": chunks[i], "source": metas[i]["source"]} for i in range(len(chunks))])
    BM25_PATH.write_text(json.dumps(existing))
    print(f"Ingested {len(chunks)} chunks from {path}")

def get_bm25():
    if not BM25_PATH.exists(): return None, []
    docs = json.loads(BM25_PATH.read_text())
    corpus = [d["text"].lower().split() for d in docs]
    return BM25Okapi(corpus), docs

if __name__ == "__main__":
    import sys
    for f in (sys.argv[1:] or list(Path("docs").rglob("*.md"))):
        ingest(str(f))
