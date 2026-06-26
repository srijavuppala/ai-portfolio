# ⚡ Project 7 — Semantic Caching Layer for LLM APIs

A drop-in proxy that sits between your app and OpenAI. Semantically similar prompts return cached responses in <5ms instead of waiting 1–3 seconds and paying per-token. Zero code changes required — just change `base_url`.

**Typical result: 30–60% cost reduction on workloads with repeated or paraphrased queries.**

---

## Architecture

```
Your App
    │
    │  POST /v1/chat/completions  (same interface as OpenAI)
    ▼
┌──────────────────────────────────────────────────┐
│  Semantic Cache Proxy (main.py)                   │
│                                                   │
│  1. Embed prompt with text-embedding-3-small      │
│  2. ChromaDB cosine search for similar prompts    │
│                                                   │
│  similarity ≥ 0.95?                               │
│    YES → return cached response (< 5ms)           │
│     NO → call OpenAI, store result, return        │
│                                                   │
│  3. Log hit/miss + similarity to SQLite           │
└──────────────────────────────────────────────────┘
         │                          │
    cache.db                  cache_vectors/
  (SQLite: entries,          (ChromaDB: embeddings)
   stats, hit_count)
         │
    dashboard.py
  (Streamlit: hit rate,
   savings, top prompts)
```

---

## Features

**Semantic matching** — catches paraphrased duplicates that exact-match caches miss. "What is 2+2?" and "Can you tell me what two plus two equals?" are the same question.

**Namespace isolation** — pass `x-cache-namespace: team-name` header to give each team its own cache bucket. Prevents cross-contamination between different use cases.

**Cache analytics** via `GET /v1/cache/stats`: hit rate, avg similarity on hits, total cost saved, cache entry count.

**Cache management** via `DELETE /v1/cache?namespace=X` to clear a specific namespace without restarting.

**Configurable threshold** — set `SIMILARITY_THRESHOLD` in `.env` (default 0.95). Lower it to be more aggressive (catch more paraphrases at the risk of slightly off answers).

---

## Setup

```bash
cd 07-semantic-caching
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Add:
#   OPENAI_API_KEY=sk-...
#   SIMILARITY_THRESHOLD=0.95
```

---

## How to Run

### Start the proxy

```bash
python src/main.py
# Proxy running at http://localhost:8000
```

### Zero-code integration

```python
# Before
from openai import OpenAI
client = OpenAI(api_key="sk-...")

# After — the only change needed
from openai import OpenAI
client = OpenAI(
    api_key="sk-...",
    base_url="http://localhost:8000/v1"
)
```

### Test cache hit/miss

```bash
# First request — MISS
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o-mini","messages":[{"role":"user","content":"What is the capital of France?"}]}'
# Response header: x-cache: MISS

# Second request (semantically identical) — HIT
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o-mini","messages":[{"role":"user","content":"Tell me the capital city of France"}]}'
# Response header: x-cache: HIT, x-cache-similarity: 0.9823
```

### View stats

```bash
curl http://localhost:8000/v1/cache/stats
# {"total_requests": 42, "cache_hits": 18, "hit_rate": 0.43, "entries": 24, "avg_hit_similarity": 0.9741}
```

### Launch dashboard

```bash
streamlit run src/dashboard.py
```

### Clear a namespace

```bash
curl -X DELETE "http://localhost:8000/v1/cache?namespace=default"
```

---

## Testing

```bash
# Run the built-in cache demo
python src/cache.py
# Sends 3 similar prompts, shows HIT/MISS and similarity scores
```

To see meaningful hit rates, send batches of semantically related questions (customer support, FAQ-style workloads work best).

---

## Deploy

### Docker Compose (recommended — includes ChromaDB persistence)

```bash
docker-compose up
# Proxy: http://localhost:8000
# Dashboard: http://localhost:8501
```

### Single container

```bash
docker build -t semantic-cache .
docker run -p 8000:8000 \
  -e OPENAI_API_KEY=sk-... \
  -e SIMILARITY_THRESHOLD=0.95 \
  -v $(pwd)/data:/app/data \
  semantic-cache
```

---

## APIs / Secrets

| Service | Purpose | Cost | Required |
|---------|---------|------|----------|
| OpenAI `text-embedding-3-small` | Prompt embeddings for cache lookup | $0.02/1M tokens | ✅ Yes |
| OpenAI (any model) | Actual LLM calls on cache miss | Normal API rates | ✅ Yes |

The proxy itself has zero infrastructure cost — ChromaDB and SQLite run in-process.

---

## Project Structure

```
07-semantic-caching/
├── src/
│   ├── main.py          # FastAPI proxy — OpenAI-compatible
│   ├── cache.py         # Semantic cache engine (embed, lookup, store)
│   ├── cache_stats.py   # Analytics: hit rate, cost saved, top prompts
│   └── dashboard.py     # Streamlit hit-rate and savings dashboard
├── cache.db             # SQLite — entries and stats (auto-created)
├── cache_vectors/       # ChromaDB vector store (auto-created)
├── requirements.txt
├── .env.example
└── README.md
```

---

*Part of the AI Engineering Portfolio — 15 production-grade AI projects*
