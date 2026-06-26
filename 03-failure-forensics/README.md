# Failure Forensics — AI Pipeline Trace Explorer

> End-to-end observability for multi-step LLM pipelines: trace every span, surface root causes automatically, and monitor failure rates over time.

---

## Architecture

```
 Input Document
       │
       ▼
┌─────────────────────────────────────────────────────┐
│  run_pipeline()                  pipeline.py         │
│                                                      │
│  ┌───────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │Extraction │→ │Classification│→ │  Validation  │→ │
│  │ (GPT-4o-  │  │ (GPT-4o-mini)│  │ (GPT-4o-mini)│  │
│  │   mini)   │  └──────────────┘  └──────────────┘  │
│  └───────────┘          │                            │
│                         ▼                            │
│                  ┌──────────────┐                    │
│                  │ Summarization│                    │
│                  │ (GPT-4o-mini)│                    │
│                  └──────────────┘                    │
│   Each step emits a Span (latency, confidence, I/O)  │
└─────────────────────┬───────────────────────────────┘
                      │ Trace object
          ┌───────────┴────────────┐
          │                        │
          ▼                        ▼
   ┌─────────────┐        ┌────────────────┐
   │  traces.db  │        │   metrics.py   │
   │  (SQLite)   │        │ metric_traces  │
   │  traces     │        │ metric_spans   │
   │  spans      │        └───────┬────────┘
   └──────┬──────┘                │
          │                       │
          ▼                       ▼
   ┌─────────────┐        ┌────────────────┐
   │ analyzer.py │        │trace_explorer  │
   │ diagnose()  │◄───────│  (Streamlit)   │
   │ (backward   │        │ timeline view  │
   │ root cause) │        │ failure rates  │
   └─────────────┘        └────────────────┘
```

---

## Features

- **4-step traced pipeline** — extraction, classification, validation, summarisation; each step emits a `Span` with latency and confidence score
- **Automatic root-cause analysis** — `analyzer.py` walks spans backward and uses GPT-4o-mini to identify the failure type (Hallucination, Misclassification, Propagation Error, etc.)
- **Metrics store** (`metrics.py`) — separate SQLite tables for `metric_traces` and `metric_spans`; provides per-step failure rates, slowest steps, and hourly throughput
- **Trace Explorer** (`trace_explorer.py`) — Streamlit UI with timeline bar chart, colour-coded span cards (green/yellow/red), failure-rate chart, and one-click root-cause diagnosis
- **Pipeline integration** — `_record(trace)` is called automatically after every pipeline run; failures in metrics recording never break the pipeline

---

## Setup

```bash
# 1. Clone and enter the project
cd 03-failure-forensics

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

### Run the demo pipeline

```bash
python src/run_demo.py
```

Processes three sample documents (invoice, ambiguous text, minimal input) and
prints a summary of trace IDs and confidence scores. Creates `traces.db` on
first run.

### Run the Trace Explorer (Streamlit)

```bash
streamlit run src/trace_explorer.py
```

Opens at `http://localhost:8501`. You will see:

- **Hero metrics** — total traces, success/degraded/failure counts
- **Step Failure Rates** — bar chart from `metrics.get_step_failure_rates()`
- **Span Timeline** — average latency per step across the last 10 traces
- **Slowest Steps** — table of top-5 steps by average duration
- **Trace Drill-Down** — select any trace, inspect each span, run root-cause diagnosis

### Run via Docker

```bash
# Build and start Streamlit dashboard
docker compose up --build

# Dashboard → http://localhost:8501
```

---

## Testing

### Smoke test (no API key required — mocks confidence scores)

```bash
python - << 'EOF'
import sys, os
os.environ.setdefault("OPENAI_API_KEY", "test")
sys.path.insert(0, "src")

# Test metrics module in isolation (no LLM calls)
from metrics import get_step_failure_rates, get_slowest_steps, get_throughput_by_hour
print("Failure rates:", get_step_failure_rates())
print("Slowest steps:", get_slowest_steps())
print("Throughput:", get_throughput_by_hour())
print("Metrics module OK")
EOF
```

### Full integration test (requires OPENAI_API_KEY)

```bash
python src/run_demo.py
```

Expected output:
```
[SUCCESS ] invoice.txt  | trace=abc12345 | confidences=[4, 4, 4, 4]
[DEGRADED] ambiguous.txt | trace=def67890 | confidences=[2, 3, 3, 3]
[FAILURE ] minimal      | trace=ghi11111 | confidences=[1, 2, 2, 2]
           → Low confidence spans: ['extraction']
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
  dashboard:
    build: .
    ports: ["8501:8501"]
    env_file: .env
    volumes:
      - ./traces.db:/app/traces.db
      - ./sample_docs:/app/sample_docs
    command: streamlit run src/trace_explorer.py --server.port 8501
```

```bash
docker compose up --build -d
```

---

## APIs and Secrets

| Service | Purpose | Model / Cost | Required? |
|---------|---------|--------------|-----------|
| OpenAI  | Pipeline steps (extraction, classification, validation, summarisation) | gpt-4o-mini (~$0.15/1M tokens) | Yes |
| OpenAI  | Root-cause diagnosis | gpt-4o-mini | Yes (only on diagnosis click) |

Set in `.env`:
```
OPENAI_API_KEY=sk-...
```

---

## Project Structure

```
03-failure-forensics/
├── src/
│   ├── pipeline.py          # 4-step traced pipeline + Trace/Span dataclasses
│   ├── analyzer.py          # Backward root-cause analysis
│   ├── metrics.py           # SQLite metrics store (step failure rates, slowest steps)
│   ├── trace_explorer.py    # Streamlit UI — timeline, failure rates, drill-down
│   ├── dashboard.py         # (legacy) simple trace list dashboard
│   ├── run_demo.py          # Runs 3 sample documents through the pipeline
│   └── __init__.py
├── sample_docs/
│   ├── invoice.txt
│   └── ambiguous.txt
├── traces.db                # Auto-created on first run
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── .env.example
```
