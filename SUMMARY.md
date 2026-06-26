# AI Portfolio — 15 Projects Summary
> From: BASWE AiEngineerAccelerator™ Guide

---

## Quick Reference Table

| # | Project | Key APIs | Deploy Target | Wow Metric |
|---|---------|----------|---------------|------------|
| 1 | Model Regression Detection | OpenAI, Slack | GitHub Actions | Blocks bad prompts before merge |
| 2 | LLM Cost Autopilot | OpenAI, Anthropic, Ollama | Docker | 60%+ cost reduction |
| 3 | Failure Forensics | OpenAI | Docker | Root cause in seconds, not hours |
| 4 | Self-Healing Docs | OpenAI, GitHub API | GitHub Actions Marketplace | Installable Action |
| 5 | LLM Output Arbitration | OpenAI + Claude + Llama | Docker | Multi-model critique catches what single-model misses |
| 6 | RAG Hybrid Search | OpenAI, Cohere | Fly.io / Railway | 23%+ relevancy improvement over dense-only |
| 7 | Semantic Cache | OpenAI, Redis, ChromaDB | Docker | 30–60% API cost cut, <5ms cache hits |
| 8 | Text-to-SQL | OpenAI | Railway | 100% destructive query block rate |
| 9 | Prompt A/B Testing | OpenAI, Slack | Docker | GitOps for prompts |
| 10 | LoRA Fine-Tuning | HuggingFace, OpenAI (judge), GPU | vLLM / Ollama | Domain perf X% → Y% |
| 11 | LLM Gateway | OpenAI, Anthropic, Redis | Docker | Multi-provider failover, <10ms overhead |
| 12 | AI Feature Flags | OpenAI, Redis | Docker | Auto-rollback on quality degradation |
| 13 | Eval Dataset Generator | OpenAI, spaCy | Cron / Lambda | Self-growing eval dataset |
| 14 | Multimodal Doc Processor | OpenAI Vision, Tesseract | Railway | 85%+ auto-approval rate |
| 15 | Agent Orchestration | OpenAI, LangGraph, Redis, Postgres | Docker-compose | Full multi-agent with human-in-the-loop |

---

## Project Summaries

### 1. Model Regression Detection System
**Folder:** `01-model-regression-detection/`

**What it does:** CI/CD pipeline that runs LLM eval on every prompt change, detects regressions, and alerts Slack.

**APIs needed:**
- OpenAI API (`gpt-4o-mini` for feature, `gpt-4o` for judge) — ~$2–5 for full test suite
- Slack Incoming Webhooks — free
- GitHub Actions — free for public repos

**How to test locally:**
```bash
cd 01-model-regression-detection
cp .env.example .env  # add your OPENAI_API_KEY
pip install -r requirements.txt
python src/eval_runner.py  # runs golden dataset eval
```

**How to deploy end-to-end:**
1. Push to GitHub
2. Add secrets: `OPENAI_API_KEY`, `SLACK_WEBHOOK_URL`
3. GitHub Action auto-triggers on any PR that modifies `/prompts/*`
4. Slack gets a message; PR gets blocked if critical regression detected

---

### 2. LLM Cost Autopilot
**Folder:** `02-llm-cost-autopilot/`

**What it does:** Routes LLM requests to cheapest capable model based on complexity classification, with async quality verification.

**APIs needed:**
- OpenAI API (GPT-4o + GPT-4o-mini) — $5 credit
- Anthropic API (Claude Sonnet + Haiku) — $5 credit
- Ollama (Llama) — free, runs locally

**How to test locally:**
```bash
cd 02-llm-cost-autopilot && pip install -r requirements.txt
python src/main.py  # starts FastAPI on :8000
curl -X POST http://localhost:8000/v1/completions \
  -H "Content-Type: application/json" \
  -d '{"messages": [{"role": "user", "content": "What is 2+2?"}]}'
# Check response for model_used field
```

**How to deploy:**
```bash
docker build -t cost-autopilot . && docker run -e OPENAI_API_KEY=... -p 8000:8000 cost-autopilot
```
Point your app at `http://localhost:8000` instead of OpenAI — zero other changes.

---

### 3. Failure Forensics Tool for AI Pipelines
**Folder:** `03-failure-forensics/`

**What it does:** Traces every step of a multi-step AI pipeline, auto-diagnoses where failures originate using backward analysis.

**APIs needed:**
- OpenAI API — $3–5 for demo workload

**How to test:**
```bash
cd 03-failure-forensics && pip install -r requirements.txt
python src/pipeline.py  # runs sample doc through 4-step pipeline, prints trace
streamlit run src/trace_explorer.py  # visual trace UI (build next)
```

**How to deploy:** `docker run -e OPENAI_API_KEY=... -p 8501:8501 failure-forensics`

---

### 4. Self-Healing Technical Documentation
**Folder:** `04-self-healing-docs/`

**What it does:** GitHub Action that detects stale docs on PRs and auto-creates fix PRs or flags issues.

**APIs needed:**
- OpenAI `text-embedding-3-small` — $0.02/1M tokens
- OpenAI `gpt-4o` / Anthropic Claude — $5 credit
- GitHub API via PyGithub — free

**How to test:**
1. Fork any well-documented repo (FastAPI, Pydantic)
2. Install your action: `.github/workflows/doc-check.yml`
3. Make a code change that breaks a doc, push PR
4. Watch the action comment on the PR with stale sections

**How to deploy:** Publish to GitHub Actions Marketplace (free). Anyone installs by referencing `your-username/self-healing-docs@v1` in their workflow.

---

### 5. LLM Output Arbitration System
**Folder:** `05-llm-output-arbitration/`

**What it does:** Routes any LLM output to 3 specialized critic agents (accuracy, logic, completeness) across different models, synthesizes a confidence-scored verdict.

**APIs needed:**
- OpenAI `gpt-4o` (accuracy critic)
- Anthropic Claude Sonnet (logic critic)
- Ollama Llama (completeness critic) — free local
- LangGraph (orchestration) — free OSS
- `instructor` library (structured outputs) — free OSS

**How to test:**
```bash
cd 05-llm-output-arbitration && pip install -r requirements.txt
python src/main.py  # starts FastAPI on :8000
curl -X POST http://localhost:8000/arbitrate \
  -d '{"output": "The capital of France is Berlin.", "question": "Capital of France?"}'
```

**How to deploy:** `docker-compose up` — runs API + optional Streamlit UI

---

### 6. RAG Pipeline with Hybrid Search
**Folder:** `06-rag-hybrid-search/`

**What it does:** Production RAG with dense vector + BM25 sparse search, reranking, inline citations, RAGAS evaluation.

**APIs needed:**
- OpenAI `text-embedding-3-small` — $0.02/1M tokens
- OpenAI `gpt-4o-mini` (generation) — $5 credit
- Cohere Rerank (optional) — 1000 req/month free
- ChromaDB — free OSS

**How to test:**
```bash
cd 06-rag-hybrid-search && pip install -r requirements.txt
python src/ingest.py your_docs/README.md  # index a document
python -c "from src.ingest import hybrid_search; print(hybrid_search('how to install?'))"
```

**How to deploy:**
- Local: `docker-compose up` with persistent ChromaDB volume
- Cloud: Fly.io (`fly deploy`) or Railway — both support persistent volumes

---

### 7. Semantic Caching Layer for LLM APIs
**Folder:** `07-semantic-caching/`

**What it does:** Drop-in proxy that serves cached responses for semantically similar prompts. Zero client code changes needed — just change base URL.

**APIs needed:**
- OpenAI `text-embedding-3-small` (for cache key embeddings) — minimal cost
- OpenAI (any model) for cache misses
- Redis — free OSS
- ChromaDB — free OSS

**How to test:**
```bash
cd 07-semantic-caching && pip install -r requirements.txt
python src/cache.py
# Watch second call hit cache with similarity score
```

**How to deploy:** `docker-compose up` — change your app's `OPENAI_BASE_URL` to `http://localhost:8000`

---

### 8. Text-to-SQL Interface with Guardrails
**Folder:** `08-text-to-sql/`

**What it does:** Translates English questions to SQL, blocks destructive operations, validates translations, scores confidence.

**APIs needed:**
- OpenAI `gpt-4o` — $5 credit
- Any SQL database (SQLite included, PostgreSQL for cloud)

**How to test:**
```bash
cd 08-text-to-sql && pip install -r requirements.txt
python src/text_to_sql.py  # creates sample DB and runs demo queries
```

**How to deploy:**
- Local: `docker-compose up` with SQLite
- Cloud: Railway (has PostgreSQL add-on, free tier)
- Env: `OPENAI_API_KEY`, `DB_PATH` or `DATABASE_URL`

---

### 9. Prompt Versioning and A/B Testing Platform
**Folder:** `09-prompt-versioning-ab-test/`

**What it does:** Git-like version control for prompts, traffic splitting between variants, statistical significance testing, auto-winner declaration.

**APIs needed:**
- OpenAI (any model) — $5 credit to run experiments
- Redis — free OSS (consistent hashing for user assignment)
- PostgreSQL — free OSS (experiment results)
- Slack Webhooks — free (winner notification)

**How to test:**
```bash
cd 09-prompt-versioning-ab-test && pip install -r requirements.txt
# Start API
uvicorn src.main:app --reload
# Create experiment
curl -X POST http://localhost:8000/experiments \
  -d '{"name": "test-v1-vs-v2", "variants": ["v1.0", "v1.1"], "weights": [50, 50]}'
```

**How to deploy:** `docker-compose up` — API + PostgreSQL + Redis + Streamlit dashboard

---

### 10. Fine-Tuning Pipeline with LoRA
**Folder:** `10-fine-tuning-lora/`

**What it does:** End-to-end LoRA fine-tuning pipeline: data prep → training → evaluation vs. base model → deployment.

**APIs needed:**
- Hugging Face Hub — free account
- OpenAI `gpt-4o` — LLM-as-judge evaluation ($5 credit)
- W&B (Weights & Biases) — free tier for experiment tracking
- GPU: RunPod (~$0.50/hr for A100), Lambda Labs, or Google Colab Pro

**How to test:**
```bash
cd 10-fine-tuning-lora && pip install -r requirements.txt
# Fine-tune (needs GPU)
python src/train.py --config configs/lora_r16.yaml
# Evaluate
python src/eval.py --base meta-llama/Llama-3-8B --finetuned ./outputs/checkpoint-final
```

**How to deploy:**
- Local: `ollama create mymodel -f Modelfile`
- Cloud: Push to HF Hub, serve with vLLM: `vllm serve my-org/my-finetuned-model`

---

### 11. LLM Gateway with Rate Limiting and Fallback
**Folder:** `11-llm-gateway/`

**What it does:** Production API gateway with per-team rate limits, budget enforcement, automatic multi-provider fallback with circuit breakers, Grafana observability.

**APIs needed:**
- OpenAI API (primary provider)
- Anthropic API (fallback provider)
- Redis — free OSS (rate limit counters)
- Prometheus + Grafana — free OSS (observability)

**How to test:**
```bash
cd 11-llm-gateway && docker-compose up
# Send authenticated request
curl http://localhost:8000/v1/chat/completions \
  -H "X-Team-ID: team-engineering" \
  -H "Authorization: Bearer team-eng-key" \
  -d '{"model": "gpt-4o-mini", "messages": [...]}'
# View Grafana at http://localhost:3000
```

**How to deploy:** `docker-compose up -d` — all teams point at this gateway instead of OpenAI directly.

---

### 12. AI Feature Flag System
**Folder:** `12-ai-feature-flags/`

**What it does:** Feature flags designed for AI — gradual percentage rollout, quality monitoring, automatic rollback when output quality degrades.

**APIs needed:**
- OpenAI `gpt-4o` — LLM-as-judge quality scoring
- Redis — free OSS (flag cache, fast lookups)
- PostgreSQL — free OSS (flag history, rollout events)
- Slack Webhooks — free (rollback alerts)

**How to test:**
```bash
cd 12-ai-feature-flags && docker-compose up
# Create flag
curl -X POST http://localhost:8000/flags \
  -d '{"key": "new-summarizer", "rollout_pct": 10}'
# Simulate degradation and watch auto-rollback
python simulate_degradation.py --flag new-summarizer
```

**How to deploy:** `docker-compose up -d` — install Python SDK in your AI services

---

### 13. Automated Eval Dataset Generator
**Folder:** `13-eval-dataset-generator/`

**What it does:** Mines production LLM logs, clusters interactions, surfaces edge cases and failures, auto-generates labeled eval test cases.

**APIs needed:**
- OpenAI `text-embedding-3-small` — embeddings for clustering
- OpenAI `gpt-4o` — auto-labeling ($5 credit)
- spaCy — NER for PII redaction (free OSS)
- UMAP + HDBSCAN — clustering (free OSS)

**How to test:**
```bash
cd 13-eval-dataset-generator && pip install -r requirements.txt
python -m spacy download en_core_web_sm
python src/ingest_logs.py --source logs/sample_production.jsonl
python src/discover.py --n-candidates 100
streamlit run src/review_ui.py  # approve/edit auto-labeled cases
```

**How to deploy:** Run as nightly cron job or GitHub Actions scheduled workflow. Output JSON appended to your eval dataset repo.

---

### 14. Multi-Modal Document Processor
**Folder:** `14-multimodal-doc-processor/`

**What it does:** Accepts PDF/image/scan, OCR with ensemble approach, LLM structured extraction, business rule validation, human review queue for low-confidence items.

**APIs needed:**
- OpenAI `gpt-4o` Vision — complex OCR fallback + extraction ($5 credit)
- Google Vision API or AWS Textract — OCR ensemble ($300 GCP credit / 1000 pages free AWS)
- Tesseract — primary OCR (free, installed in Docker image)
- PyMuPDF — PDF parsing (free OSS)
- Redis + Celery — async queue (free OSS)

**How to test:**
```bash
cd 14-multimodal-doc-processor && docker-compose up
curl -X POST http://localhost:8000/process \
  -F "file=@sample_invoice.pdf"
# Returns extracted fields + confidence + validation results
```

**How to deploy:** `docker-compose up` — includes Tesseract. For cloud: Railway with persistent storage for document files.

---

### 15. Agent Orchestration System
**Folder:** `15-agent-orchestration/`

**What it does:** Multi-agent platform: supervisor decomposes tasks → delegates to specialized agents (research, code, data, write) → persistent 3-tier memory → human approval queue → full observability.

**APIs needed:**
- OpenAI `gpt-4o` — supervisor + agents ($10–20 for realistic demo)
- Tavily or Serper — web search for Research Agent (1000 req/month free)
- Redis — working memory (free OSS)
- PostgreSQL — episodic memory + state (free OSS)
- ChromaDB — long-term vector memory (free OSS)
- LangGraph — agent orchestration (free OSS)
- Docker — code execution sandbox (free OSS)

**How to test:**
```bash
cd 15-agent-orchestration && docker-compose up
curl -X POST http://localhost:8000/tasks \
  -d '{"goal": "Research top 3 LLM providers, compare pricing, write a recommendation report"}'
# Watch agents decompose and execute the task
# Approve code execution step in the human review UI
```

**How to deploy:** `docker-compose up -d` — runs all 7 services (API, Redis, PostgreSQL, ChromaDB, Celery workers, trace UI, review UI)

---

## Recommended Build Order

For job hunting, build **2-3 deep** rather than all 15 shallow. Recommended combos by role:

**AI Platform Engineer:** Projects 1 + 2 + 11 (regression detection + cost optimization + gateway)

**ML Engineer:** Projects 10 + 1 + 13 (fine-tuning + regression testing + eval dataset)

**Full-Stack AI:** Projects 6 + 8 + 15 (RAG + text-to-SQL + agents)

**AI Infra:** Projects 11 + 12 + 7 (gateway + feature flags + semantic cache)

---

## Common Setup Steps (All Projects)
```bash
# 1. Clone / open project folder
cd <project-folder>

# 2. Create virtual environment
python3 -m venv venv && source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up environment
cp .env.example .env
# Edit .env with your API keys

# 5. Run
python src/main.py  # or see project-specific instructions above
```
