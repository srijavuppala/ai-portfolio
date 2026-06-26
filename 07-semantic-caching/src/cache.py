"""Semantic cache engine."""
import os, json, hashlib, sqlite3
from pathlib import Path
from openai import OpenAI
import chromadb
from dotenv import load_dotenv

load_dotenv()
oa = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "0.95"))
DB_PATH   = Path(__file__).parent.parent / "cache.db"
CHROMA    = chromadb.PersistentClient(path=str(Path(__file__).parent.parent / "cache_vectors"))
coll      = CHROMA.get_or_create_collection("semantic_cache", metadata={"hnsw:space":"cosine"})

def _init():
    c = sqlite3.connect(DB_PATH)
    c.execute("""CREATE TABLE IF NOT EXISTS entries(
        id TEXT PRIMARY KEY, prompt TEXT, response TEXT, model TEXT,
        namespace TEXT, ts TEXT, hit_count INT DEFAULT 0)""")
    c.execute("""CREATE TABLE IF NOT EXISTS stats(
        ts TEXT, namespace TEXT, cache_result TEXT, similarity REAL)""")
    c.commit(); c.close()
_init()

def embed(text: str) -> list[float]:
    return oa.embeddings.create(model="text-embedding-3-small", input=[text]).data[0].embedding

def _key(prompt: str, namespace: str) -> str:
    return hashlib.sha256(f"{namespace}:{prompt}".encode()).hexdigest()[:16]

def lookup(prompt: str, namespace: str = "default") -> tuple[str|None, float]:
    emb = embed(prompt)
    results = coll.query(query_embeddings=[emb], n_results=1,
                         where={"namespace": namespace},
                         include=["documents","distances","metadatas"])
    if not results["ids"][0]: return None, 0.0
    distance = results["distances"][0][0]
    similarity = 1 - distance
    if similarity >= THRESHOLD:
        entry_id = results["metadatas"][0][0]["entry_id"]
        c = sqlite3.connect(DB_PATH)
        row = c.execute("SELECT response FROM entries WHERE id=?", (entry_id,)).fetchone()
        c.execute("UPDATE entries SET hit_count=hit_count+1 WHERE id=?", (entry_id,))
        c.execute("INSERT INTO stats VALUES(datetime('now'),?,'HIT',?)", (namespace, similarity))
        c.commit(); c.close()
        return (row[0] if row else None), similarity
    c = sqlite3.connect(DB_PATH); c.execute("INSERT INTO stats VALUES(datetime('now'),?,'MISS',?)", (namespace, similarity)); c.commit(); c.close()
    return None, similarity

def store(prompt: str, response: str, model: str, namespace: str = "default"):
    emb = embed(prompt)
    entry_id = _key(prompt, namespace)
    coll.upsert(documents=[prompt], embeddings=[emb], ids=[entry_id],
                metadatas=[{"namespace": namespace, "entry_id": entry_id}])
    c = sqlite3.connect(DB_PATH)
    c.execute("INSERT OR REPLACE INTO entries(id,prompt,response,model,namespace,ts) VALUES(?,?,?,?,?,datetime('now'))",
              (entry_id, prompt, response, model, namespace))
    c.commit(); c.close()

def get_stats() -> dict:
    c = sqlite3.connect(DB_PATH)
    total = c.execute("SELECT COUNT(*) FROM stats").fetchone()[0]
    hits  = c.execute("SELECT COUNT(*) FROM stats WHERE cache_result='HIT'").fetchone()[0]
    entries = c.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
    avg_sim = c.execute("SELECT AVG(similarity) FROM stats WHERE cache_result='HIT'").fetchone()[0] or 0
    c.close()
    return {"total_requests": total, "cache_hits": hits,
            "hit_rate": hits/total if total else 0, "entries": entries, "avg_hit_similarity": round(avg_sim,4)}
