# LLM Output Arbitration System

> Three specialized critic agents evaluate any LLM output in parallel, then a confidence-weighted synthesis engine delivers a final APPROVED / REVIEW / REJECTED verdict with full issue tracking.

---

## Architecture

```
 Question + LLM Output
          │
          ▼
┌─────────────────────────────────────────────────────┐
│  arbitrate()                   arbitrator.py         │
│                                                      │
│  ┌──────────────────────────────────────────────┐   │
│  │        ThreadPoolExecutor (3 workers)         │   │
│  │                                              │   │
│  │  ┌──────────────┐  ┌────────────┐  ┌──────────┐ │
│  │  │ accuracy_    │  │ logic_     │  │complete- │ │
│  │  │ critic()     │  │ critic()   │  │ness_     │ │
│  │  │ (GPT-4o-mini)│  │(GPT-4o-   │  │critic()  │ │
│  │  │              │  │  mini)     │  │(GPT-4o-  │ │
│  │  │ Critique:    │  │ Critique:  │  │  mini)   │ │
│  │  │ score 1-5    │  │ score 1-5  │  │score 1-5 │ │
│  │  │ issues[]     │  │ issues[]   │  │issues[]  │ │
│  │  │ confidence   │  │ confidence │  │confidence│ │
│  │  └──────┬───────┘  └─────┬──────┘  └────┬─────┘ │
│  └─────────┼────────────────┼───────────────┼──────┘│
│            └────────────────┼───────────────┘        │
│                             ▼                         │
│                    synthesize(critiques)               │
│                    confidence-weighted avg             │
│                    cross-model agreement check        │
│                    status = APPROVED|REVIEW|REJECTED  │
└─────────────────────────────┬───────────────────────┘
                              │ result dict
              ┌───────────────┴───────────────┐
              │                               │
              ▼                               ▼
     ┌────────────────┐             ┌──────────────────┐
     │  history.py    │             │   main.py        │
     │  arb_history   │             │   FastAPI        │
     │  (SQLite)      │             │   POST /arbitrate│
     │  save / stats  │             │   GET  /history  │
     └────────┬───────┘             │   GET  /stats    │
              │                     └──────────────────┘
              ▼
     ┌────────────────┐
     │ dashboard.py   │
     │ (Streamlit)    │
     │ Hero metrics   │
     │ Score charts   │
     │ Trend line     │
     │ Recent table   │
     └────────────────┘
```

---

## Features

- **Three independent critics** (`critics.py`) — Accuracy, Logic, and Completeness each run as separate GPT-4o-mini calls with structured JSON output; issues are tagged by severity (low / medium / high)
- **Parallel execution** — all three critics run concurrently via `ThreadPoolExecutor`, reducing wall-clock time by ~3x
- **Confidence-weighted synthesis** (`arbitrator.py`) — final score is a weighted average where each critic's contribution is scaled by its self-reported confidence score
- **Cross-model agreement detection** — flags dimension pairs where scores diverge by more than 1 point
- **Arbitration history** (`history.py`) — SQLite store with per-dimension score columns, consensus flag, and full query API (`get_recent`, `get_stats`, `get_score_trend`)
- **Streamlit dashboard** (`dashboard.py`) — hero metrics, score breakdown bar chart, daily trend line chart, recent arbitrations table with expandable verdict details, and a live test panel in the sidebar
- **FastAPI service** (`main.py`) — REST API with `/arbitrate`, `/history`, `/stats`, and `/health` endpoints; every arbitration is auto-saved to history

---

## Setup

```bash
# 1. Enter the project directory
cd 05-llm-output-arbitration

# 2. Create a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env and add your OpenAI API key:
#   OPENAI_API_KEY=sk-...
```

---

## Running

### FastAPI service (REST API)

```bash
python src/main.py
# → http://localhost:8000
# → http://localhost:8000/docs  (Swagger UI)
```

**Arbitrate an output:**
```bash
curl -X POST http://localhost:8000/arbitrate \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the capital of France?", "output": "The capital is Berlin."}'
```

**Get recent history:**
```bash
curl http://localhost:8000/history?n=10
```

**Get aggregate stats:**
```bash
curl http://localhost:8000/stats
```

### Streamlit dashboard

```bash
streamlit run src/dashboard.py
# → http://localhost:8501
```

Use the sidebar to run live arbitrations. The main panel shows:
- **Hero metrics** — total arbitrations, avg score, consensus rate, approvals
- **Score Breakdown** — bar chart of avg accuracy / logic / completeness
- **Verdict Distribution** — count of APPROVED / REVIEW / REJECTED
- **Daily Trend** — line chart of average score per day
- **Recent Table** — last 20 arbitrations with expandable verdict details

### Run via Docker Compose

```bash
docker compose up --build

# API   → http://localhost:8000
# Dashboard → http://localhost:8501
```

---

## API Reference

### `POST /arbitrate`

Request body:
```json
{
  "question": "string",
  "output":   "string"
}
```

Response:
```json
{
  "overall_score": 3.67,
  "status": "REVIEW",
  "scores": {"accuracy": 4, "logic": 3, "completeness": 4},
  "top_issues": [
    {"dimension": "logic", "quote": "...", "problem": "...", "severity": "high", "weight": 3}
  ],
  "agreements": ["accuracy vs completeness"],
  "disagreements": ["accuracy vs logic"],
  "critiques": [...],
  "history_id": 7
}
```

### `GET /history?n=20`

Returns last N arbitration records. Default `n=20`, max `200`.

### `GET /stats`

```json
{
  "total": 42,
  "avg_final_score": 3.81,
  "avg_accuracy_score": 3.95,
  "avg_logic_score": 3.72,
  "avg_completeness_score": 3.76,
  "consensus_rate": 0.714,
  "verdict_distribution": {"APPROVED": 18, "REVIEW": 20, "REJECTED": 4}
}
```

---

## Testing

### Unit test — synthesis logic (no API key needed)

```bash
python - << 'EOF'
import sys; sys.path.insert(0, "src")
from critics import Critique, Issue
from arbitrator import synthesize

critiques = [
    Critique(dimension="accuracy",     score=4, confidence=4, issues=[]),
    Critique(dimension="logic",        score=3, confidence=3, issues=[
        Issue(quote="X implies Y", problem="Non-sequitur", severity="medium")
    ]),
    Critique(dimension="completeness", score=4, confidence=5, issues=[]),
]
result = synthesize(critiques)
print(f"Status: {result['status']}")
print(f"Score:  {result['overall_score']}")
print(f"Agreements: {result['agreements']}")
EOF
```

Expected output: `Status: REVIEW`, score near `3.7`.

### Integration test (requires OPENAI_API_KEY)

```bash
python - << 'EOF'
import sys, os
sys.path.insert(0, "src")
from arbitrator import arbitrate

result = arbitrate(
    "Explain why the sky is blue.",
    "The sky is blue because of Rayleigh scattering — shorter blue wavelengths scatter more than longer red ones."
)
print(f"Status: {result['status']},  Score: {result['overall_score']}")
EOF
```

---

## Deploying with Docker

```dockerfile
# Dockerfile (already present)
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
```

```yaml
# docker-compose.yml (already present)
services:
  api:
    build: .
    ports: ["8000:8000"]
    env_file: .env
    command: python src/main.py

  dashboard:
    build: .
    ports: ["8501:8501"]
    env_file: .env
    volumes:
      - ./arbitrations.db:/app/arbitrations.db
    command: streamlit run src/dashboard.py --server.port 8501
```

```bash
# Start both services
docker compose up --build -d

# Stop
docker compose down
```

---

## APIs and Secrets

| Service | Purpose | Model / Cost | Required? |
|---------|---------|--------------|-----------|
| OpenAI | Accuracy critic | gpt-4o-mini (~$0.15/1M tokens) | Yes |
| OpenAI | Logic critic | gpt-4o-mini | Yes |
| OpenAI | Completeness critic | gpt-4o-mini | Yes |

All three critics run in parallel so the total cost per arbitration is approximately 3 × (input + output tokens for a single critic call).

Set in `.env`:
```
OPENAI_API_KEY=sk-...
```

---

## Project Structure

```
05-llm-output-arbitration/
├── src/
│   ├── arbitrator.py     # Orchestrates critics, synthesizes verdict, writes to SQLite
│   ├── critics.py        # Three critic agents: accuracy, logic, completeness
│   ├── history.py        # Arbitration history store (save, get_recent, get_stats)
│   ├── dashboard.py      # Streamlit UI: hero metrics, charts, recent table
│   ├── main.py           # FastAPI service: /arbitrate, /history, /stats, /health
│   └── __init__.py
├── arbitrations.db       # Auto-created on first run
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── .env.example
```
