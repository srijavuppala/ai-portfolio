# Project 7: Semantic Caching Layer for LLM APIs

## What You're Building
A middleware caching service that detects semantically similar LLM requests and serves cached responses, cutting latency to near-zero and reducing API costs by 30–60%.

## Phases & Tasks

### Phase 1: Semantic Cache Core (Day 1–3)
- [ ] Embed incoming prompts with text-embedding-3-small
- [ ] Store (embedding, response) pairs in vector store
- [ ] Similarity lookup: cosine similarity vs. cache entries, configurable threshold (default 0.95)
- [ ] Cache key: namespace + hash of key generation params (temperature, max_tokens, model)

### Phase 2: Drop-In Proxy API (Day 3–5)
- [ ] FastAPI service mirroring OpenAI chat completions API contract exactly
- [ ] Cache-hit response: add `x-cache: HIT` header + `x-cache-similarity` score
- [ ] Cache-miss flow: forward to actual OpenAI, store response, return
- [ ] TTL-based expiration (configurable per namespace)

### Phase 3: Cache Management (Day 5–7)
- [ ] LRU eviction when cache exceeds size limit
- [ ] Namespace support for different apps/use-cases
- [ ] Similarity threshold configurability per namespace
- [ ] Manual invalidation endpoints

### Phase 4: Observability (Day 7–9)
- [ ] Prometheus metrics: hit rate, cache size, eviction rate, similarity distribution
- [ ] Grafana dashboard: real-time hit rate, cost savings, latency comparison (cached vs. uncached P50/P95)
- [ ] Near-miss analyzer: queries just below threshold that could be tuned

### Phase 5: Testing & Benchmarking (Day 9–12)
- [ ] Load test with realistic prompt distributions
- [ ] Measure hit rate across different similarity thresholds
- [ ] Cost savings report: API calls made vs. calls that would have been made

### Phase 6: Polish (Day 12–14)
- [ ] Docker-compose: proxy + Redis (working memory) + ChromaDB (embeddings)
- [ ] README with headline: "30–60% cost reduction, <5ms cache hit latency"

## APIs Needed
| API | Purpose | Free Tier? |
|-----|---------|-----------|
| OpenAI text-embedding-3-small | Prompt embeddings | $0.02/1M tokens |
| OpenAI (any model) | Cache-miss forwarding | $5 credit |
| Redis | Fast cache metadata | Free OSS |
| ChromaDB or Qdrant | Embedding vector store | Free OSS |

## How to Test
```bash
# Start proxy
docker-compose up

# Point your app at the proxy instead of OpenAI
OPENAI_BASE_URL=http://localhost:8000

# Send same question twice
curl http://localhost:8000/v1/chat/completions -d '{"messages": [...]}'
# Second call returns x-cache: HIT with near-zero latency
```

## How to Deploy
1. `docker-compose up -d`
2. Set `OPENAI_API_KEY` for cache-miss forwarding
3. Change your app's `OPENAI_BASE_URL` — zero other code changes

## Portfolio Talking Point
"I built a semantic cache proxy that reduces LLM API costs by 50%+ with zero code changes in client apps — just a base URL swap."
