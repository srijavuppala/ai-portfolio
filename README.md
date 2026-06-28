# 🤖 AI Engineering Portfolio — 15 Production-Grade Projects

15 end-to-end AI engineering projects covering the full production stack: evaluation, cost optimization, RAG, fine-tuning, agents, gateways, and more. Each project is self-contained with working code, a FastAPI or Streamlit interface, SQLite persistence, and deployment instructions.

---

## Projects

| # | Project | What it does | Key tech |
|---|---------|-------------|----------|
| [01](./01-model-regression-detection/) | **Model Regression Detection** | CI/CD eval pipeline — blocks bad prompts before merge | OpenAI, LLM-as-judge, GitHub Actions, Slack |
| [02](./02-llm-cost-autopilot/) | **LLM Cost Autopilot** | Routes to cheapest capable model, 60–80% cost reduction | FastAPI, async quality verification, Streamlit |
| [03](./03-failure-forensics/) | **Failure Forensics** | Backward trace analysis — root cause in seconds | OpenAI, pipeline tracing, SQLite |
| [04](./04-self-healing-docs/) | **Self-Healing Docs** | Detects stale docs on PRs, auto-creates fix PRs | GitHub API, embeddings, GitHub Actions |
| [05](./05-llm-output-arbitration/) | **Output Arbitration** | 3 critic agents score every response, synthesizes verdict | Multi-model, ThreadPoolExecutor, FastAPI |
| [06](./06-rag-hybrid-search/) | **RAG Hybrid Search** | Dense + BM25 sparse search with RRF fusion | ChromaDB, rank_bm25, citation extraction |
| [07](./07-semantic-caching/) | **Semantic Cache** | Drop-in proxy — cache hits in <5ms, 30–60% cost cut | ChromaDB cosine similarity, FastAPI |
| [08](./08-text-to-sql/) | **Text-to-SQL** | NL → SQL with 100% destructive query block rate | GPT-4o, sqlparse, guardrails |
| [09](./09-prompt-versioning-ab-test/) | **Prompt A/B Testing** | Statistically rigorous prompt experiments, auto-winner | z-test, consistent hashing, Slack alerts |
| [10](./10-fine-tuning-lora/) | **LoRA Fine-Tuning** | End-to-end: data prep → train → eval vs base → deploy | PEFT, TRL, GPT-4o judge, vLLM |
| [11](./11-llm-gateway/) | **LLM Gateway** | Per-team rate limits, budgets, allowlists, fallback | FastAPI, YAML config, multi-provider |
| [12](./12-ai-feature-flags/) | **AI Feature Flags** | Gradual rollout with quality monitoring + auto-rollback | OpenAI judge, SQLite, Streamlit |
| [13](./13-eval-dataset-generator/) | **Eval Dataset Generator** | Mines prod logs, clusters edge cases, auto-labels | UMAP, HDBSCAN, PII redaction |
| [14](./14-multimodal-doc-processor/) | **Multimodal Doc Processor** | PDF/image → structured data, Tesseract + GPT-4o Vision | OCR ensemble, FastAPI, validation |
| [15](./15-agent-orchestration/) | **Agent Orchestration** | Multi-agent with 3-tier memory, human-in-the-loop | GPT-4o, LangGraph, ChromaDB |

---

## Quickstart (any project)

```bash
cd <project-folder>
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Add your OPENAI_API_KEY to .env
python src/main.py        # or eval_runner.py / see project README
```

---

## What you need

- **Python 3.11+**
- **OpenAI API key** (all projects — ~$2–5 credit covers most demos)
- **Anthropic API key** (Projects 2, 5, 11 — optional fallback)
- **Docker** (optional — all projects have Dockerfiles)

---

## Project highlights

### Project 1 — CI/CD Eval Pipeline
Run `python src/eval_runner.py` → generates an HTML diff report, checks drift across last 7 runs, alerts Slack. Blocks GitHub PRs on regression.

### Project 2 — Cost Autopilot
Change one line in your app (`base_url="http://localhost:8000/v1"`) to start saving 60–80% on LLM costs immediately. Dashboard shows cumulative savings vs baseline.

### Project 6 — Hybrid RAG
`python src/ingest.py your_docs/` → `python src/rag.py "your question"`. RAGAS evaluation shows hybrid retrieval beats dense-only by 10–25% on context precision.

### Project 11 — LLM Gateway
All teams point at the gateway instead of OpenAI. One `config/teams.yaml` controls budgets, rate limits, and model access for every team.

### Project 15 — Agent Orchestration
`POST /tasks {"goal": "Research vector databases and write a comparison report"}` → Supervisor decomposes → Research + Write agents execute → report in your output folder.

---

## Recommended build order by role

**AI Platform Engineer** → Projects 1 + 2 + 11 (regression detection + cost optimization + gateway)

**ML Engineer** → Projects 10 + 1 + 13 (fine-tuning + regression testing + eval dataset)

**Full-Stack AI** → Projects 6 + 8 + 15 (RAG + text-to-SQL + agents)

**AI Infra** → Projects 11 + 12 + 7 (gateway + feature flags + semantic cache)

---

## 🚀 Making These Projects Resume-Worthy

See **[RESUME_WORTHINESS_GUIDE.md](RESUME_WORTHINESS_GUIDE.md)** for a comprehensive plan to take these projects from "good tutorial code" to **production-grade, interview-ready portfolio pieces**.

**What the guide covers:**
- 3-tier impact framework (Must-Do → High Impact → Polish)
- Top 5 projects to prioritize by interview ROI
- Per-project specific recommendations with interview talking points
- Copy-paste templates for: tests, CI/CD, architecture docs, benchmarks, and more
- A 4-week implementation plan

**Quick start:**
```bash
# Apply templates to any project in 30 seconds
python apply_templates.py 01-model-regression-detection

# Then edit pyproject.toml, tests/, Makefile, and run:
make all  # format + lint + type-check + test
```

### Templates available in `templates/`:
| Template | Purpose |
|----------|---------|
| `pyproject.toml` | Modern Python packaging + dev dependencies |
| `tests/` | pytest suite with fixtures, mock patterns, parametrize examples |
| `.github/workflows/ci.yml` | GitHub Actions: test + lint + type-check + build |
| `Makefile` | Standard commands (`make test`, `make lint`, `make all`) |
| `LICENSE` | MIT license |
| `ARCHITECTURE.md` | Design decision records (ADRs) |
| `CONTRIBUTING.md` | Contribution guidelines |
| `PRODUCTION_READINESS.md` | Deployment checklist, runbooks, cost estimates |
| `SECURITY.md` | Threat model, mitigation strategies |
| `BENCHMARKS.md` | Performance comparison template |
| `CHANGELOG.md` | Version history |
| `GITHUB_PROFILE_README.md` | GitHub profile README template |

---

*Built as a portfolio for AI engineering roles. Each project is interview-ready with working code, architecture diagrams, and deployment guides.*
