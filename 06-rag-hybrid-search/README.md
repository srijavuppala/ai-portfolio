# 🔍 Project 6 — RAG Pipeline with Hybrid Search

A production RAG system combining dense vector search (ChromaDB) and sparse keyword search (BM25) via Reciprocal Rank Fusion (RRF). Delivers measurably better retrieval than either approach alone, with citation-aware answer generation and built-in RAGAS-style evaluation.

---

## Architecture

```
Documents
    │
    ▼
┌─────────────────────────────────────────────────────┐
│  ingest.py                                           │
│  chunk (400 words, 60 overlap) → embed               │
│  → ChromaDB (dense vectors)                          │
│  → bm25_index.json (sparse corpus)                  │
└──────────────────────────┬──────────────────────────┘
                           │
                     User query
                           │
          ┌────────────────┼─────────────────┐
          ▼                                   ▼
   Dense search                        BM25 search
   (cosine similarity)                 (keyword TF-IDF)
   ChromaDB top-10                     rank_bm25 top-10
          │                                   │
          └──────────────┬────────────────────┘
                         ▼
                   RRF Fusion
                (Reciprocal Rank)
                   top-5 docs
                         │
                         ▼
              citation_extractor.py
              GPT-4o-mini generates answer
              with inline [Doc N] citations
                         │
                         ▼
                   Final answer
               + citation map
```

---

## Features

**Hybrid retrieval** fuses dense (semantic) and sparse (keyword) search — neither alone is best. Dense retrieval handles paraphrasing; BM25 handles exact terms. RRF combines rankings without needing score normalization.

**Citation-aware generation** instructs the model to cite every claim with `[Doc 1]`, `[Doc 2]`, etc. The `citation_extractor.py` validates that all citations exist in the retrieved context.

**RAGAS-style evaluation** in `evaluator.py` scores three dimensions: context precision (was retrieved content relevant?), answer faithfulness (did the answer stay grounded in context?), and answer relevancy (did it address the question?).

**Streamlit explorer** in `dashboard.py` lets you search interactively, compare dense-only vs hybrid results side-by-side, and view per-chunk retrieval scores.

---

## Setup

```bash
cd 06-rag-hybrid-search
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Add: OPENAI_API_KEY=sk-...
```

---

## How to Run

### Ingest documents

```bash
# Ingest a single file
python src/ingest.py docs/my_document.md

# Ingest all markdown in a folder
python src/ingest.py docs/
```

### Query

```bash
python -c "
from src.retriever import retrieve
results = retrieve('How do I configure authentication?')
for r in results:
    print(r['source'], r['text'][:100])
"
```

### Ask a question with citations

```bash
python src/citation_extractor.py "What are the main configuration options?"
```

### Launch the interactive explorer

```bash
streamlit run src/dashboard.py
# Opens at http://localhost:8501
```

### Run RAGAS-style evaluation

```bash
python src/evaluator.py
# Runs 5 sample questions, scores retrieval and generation quality
# Results saved to eval_results.db
```

---

## Testing

```bash
# Index the sample docs included in the repo
python src/ingest.py sample_docs/

# Run the retrieval evaluation
python src/evaluator.py

# Expected output:
# Context Precision:  0.82
# Answer Faithfulness: 0.91
# Answer Relevancy:   0.88
```

To compare dense-only vs hybrid, comment out the BM25 branch in `retriever.py` and re-run `evaluator.py` — hybrid typically scores 10–25% higher on context precision.

---

## Deploy

### Docker

```bash
docker build -t rag-hybrid .
docker run -p 8000:8000 -p 8501:8501 \
  -e OPENAI_API_KEY=sk-... \
  -v $(pwd)/chroma_db:/app/chroma_db \
  rag-hybrid
```

### Fly.io / Railway

Both support persistent volumes — mount `/app/chroma_db` to keep the vector index between deployments.

---

## APIs / Secrets

| Service | Purpose | Cost | Required |
|---------|---------|------|----------|
| OpenAI `text-embedding-3-small` | Document + query embeddings | $0.02/1M tokens | ✅ Yes |
| OpenAI `gpt-4o-mini` | Answer generation + RAGAS judge | ~$0.01/10 queries | ✅ Yes |

---

## Project Structure

```
06-rag-hybrid-search/
├── src/
│   ├── ingest.py              # Chunk, embed, store in ChromaDB + BM25
│   ├── retriever.py           # Dense + sparse search with RRF fusion
│   ├── citation_extractor.py  # Generates answers with inline citations
│   ├── evaluator.py           # RAGAS-style eval (precision, faithfulness, relevancy)
│   ├── rag.py                 # End-to-end RAG pipeline
│   ├── dashboard.py           # Streamlit explorer
│   └── main.py                # FastAPI endpoint
├── chroma_db/                 # Persistent vector store (auto-created)
├── bm25_index.json            # BM25 corpus (auto-created)
├── sample_docs/               # Test documents
├── requirements.txt
├── .env.example
└── README.md
```

---

*Part of the AI Engineering Portfolio — 15 production-grade AI projects*
