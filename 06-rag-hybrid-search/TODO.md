# Project 6: RAG Pipeline with Hybrid Search

## What You're Building
A production-grade RAG system with dense vector + sparse keyword hybrid search, grounded answers with inline source citations, and a full evaluation framework.

## Phases & Tasks

### Phase 1: Ingestion & Chunking (Day 1–3)
- [ ] Multi-format loader: markdown, txt, HTML, PDF → clean plaintext with metadata
- [ ] 3 chunking strategies: fixed-size with overlap, recursive, semantic
- [ ] Chunk metadata: source file, section heading, page number, chunk index

### Phase 2: Hybrid Indexing (Day 3–6)
- [ ] Dense index: OpenAI embeddings → ChromaDB or Qdrant
- [ ] Sparse index: BM25 via `rank_bm25` library
- [ ] Hybrid retrieval: weighted combination of dense + sparse scores (RRF fusion)
- [ ] Reranking: Cohere reranker or cross-encoder for top-K results

### Phase 3: Generation & Grounding (Day 6–9)
- [ ] Context assembly: retrieved chunks → structured prompt
- [ ] Grounded answer generation with inline citations [Source: filename, section]
- [ ] Multi-dimensional confidence: retrieval confidence, answer groundedness, completeness
- [ ] "I don't know" graceful fallback when retrieval confidence is low

### Phase 4: Evaluation Framework (Day 9–11)
- [ ] RAGAS metrics: faithfulness, answer relevancy, context precision, context recall
- [ ] Golden QA dataset: 50+ question-answer pairs from your docs
- [ ] Benchmark different chunking strategies and retrieval configs

### Phase 5: API & UI (Day 11–13)
- [ ] FastAPI `POST /query` endpoint
- [ ] Streamlit UI: query box + answer + cited sources highlighted
- [ ] Admin UI: ingest new docs, view index stats

### Phase 6: Polish (Day 13–14)
- [ ] Benchmark report: hybrid vs. dense-only vs. sparse-only comparison
- [ ] Deploy to Fly.io or Railway with persistent volume for ChromaDB

## APIs Needed
| API | Purpose | Free Tier? |
|-----|---------|-----------|
| OpenAI text-embedding-3-small | Document + query embeddings | $0.02/1M tokens |
| OpenAI GPT-4o-mini | Answer generation | $5 credit |
| Cohere Rerank | Reranking (optional) | 1000 req/month free |
| ChromaDB | Vector store | Free OSS |

## How to Test
```bash
# Ingest docs
python ingest.py --docs ./docs/

# Query
curl -X POST http://localhost:8000/query \
  -d '{"question": "How do I configure the database connection?"}'
```

## How to Deploy
- **Local**: `docker-compose up`
- **Cloud**: Fly.io (`fly deploy`) or Railway
- Persistent volume for ChromaDB vector store

## Portfolio Talking Point
"I built hybrid RAG combining BM25 + dense embeddings with reranking, evaluated with RAGAS metrics — showing 23% improvement in answer relevancy over dense-only retrieval."
