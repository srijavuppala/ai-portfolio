# 12 — AI Feature Flags

Gradual rollout engine for AI model changes with automated quality-gate monitoring, auto-rollback on degradation, a management dashboard, full audit trail, and a drop-in Python SDK.

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                     Your Application                    │
│                                                         │
│   FlagClient.is_enabled("new-model", user_id)          │
│        │                                                │
│        ▼  (local TTL cache, 30s default)                │
│   ┌─────────┐                                           │
│   │  cache  │──miss──► FastAPI Gateway (:8000)          │
│   └─────────┘              │                            │
│        │                   ▼                            │
│        │          ┌─────────────────┐                   │
│        │          │   flags.db      │                   │
│        │          │  ┌───────────┐  │                   │
│        └──────────┤  │  flags    │  │                   │
│                   │  │  obs.     │  │                   │
│                   │  │  events   │  │                   │
│  record_quality() │  │  audit    │  │                   │
│  ───────────────► │  └───────────┘  │                   │
│                   └────────┬────────┘                   │
│                            │ auto-rollback               │
│                            │ if quality drops            │
└────────────────────────────┼────────────────────────────┘
                             │
                    ┌────────▼──────────┐
                    │  Streamlit Dash.  │
                    │  (src/dashboard)  │
                    │  • flag list      │
                    │  • quality chart  │
                    │  • rollout slider │
                    │  • audit log      │
                    └───────────────────┘
```

---

## Features

| Component | Description |
|-----------|-------------|
| `src/flags.py` | Core engine: consistent hashing, gradual rollout, shadow mode, auto-rollback |
| `src/main.py` | FastAPI REST gateway — evaluate, observe, update rollout |
| `src/simulate.py` | Demo simulation: creates a flag, runs 50 observations, triggers auto-rollback |
| `src/dashboard.py` | Streamlit UI: flag list, quality charts, pause/resume, rollout slider, audit view |
| `src/audit_log.py` | SQLite audit trail for all flag mutations with typed event schema |
| `src/sdk.py` | Drop-in Python client with TTL cache and graceful degradation |

### How AI feature flags differ from regular flags

Standard feature flags toggle UI or product behaviour. AI feature flags need an additional quality gate: even if a new model *looks* ready, it may degrade for a subset of users. This system:

1. **Assigns variants consistently** per user (MD5 hash — same user always gets same variant)
2. **Runs shadow mode** — experimental model runs but baseline result is returned; quality is still measured
3. **Monitors quality** after every 10 observations; auto-rolls back if experimental quality falls below threshold OR is more than 10% below baseline
4. **Logs everything** to the audit table for compliance and post-mortems

---

## Setup

```bash
cd 12-ai-feature-flags
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add OPENAI_API_KEY
```

---

## Running

### Start the API gateway

```bash
cd src
python main.py
# API now at http://localhost:8000
# Docs at http://localhost:8000/docs
```

### Create a flag

```bash
curl -X POST http://localhost:8000/flags \
  -H "Content-Type: application/json" \
  -d '{"key": "new-summarizer", "rollout_pct": 10, "quality_threshold": 0.85}'
```

### Evaluate for a user

```bash
curl "http://localhost:8000/flags/new-summarizer/evaluate?user_id=alice"
# {"variant": "baseline"}  or  {"variant": "experimental"}
```

### Report quality

```bash
curl -X POST http://localhost:8000/flags/new-summarizer/observe \
  -H "Content-Type: application/json" \
  -d '{"flag_key":"new-summarizer","variant":"experimental","user_id":"alice","quality_score":0.91}'
```

### Update rollout %

```bash
curl -X PUT http://localhost:8000/flags/new-summarizer/rollout \
  -H "Content-Type: application/json" \
  -d '{"pct": 50, "reason": "quality looks good at 10%"}'
```

### Run the demo simulation (auto-rollback demo)

```bash
# (gateway must be running)
python src/simulate.py
```

---

## Using the SDK in your application

```python
from src.sdk import FlagClient

client = FlagClient("http://localhost:8000", ttl_seconds=30)

def summarize(text: str, user_id: str) -> str:
    import time
    t0 = time.monotonic()

    if client.is_enabled("new-summarizer", user_id):
        result = new_model_summarize(text)
        variant = "experimental"
    else:
        result = old_model_summarize(text)
        variant = "baseline"

    score = evaluate_quality(result)
    client.record_quality(
        "new-summarizer",
        user_id,
        score=score,
        variant=variant,
        latency_ms=(time.monotonic() - t0) * 1000,
    )
    return result
```

The SDK caches flag evaluations for `ttl_seconds` per user. If the gateway is unreachable, it falls back to the last cached value or the configured `default` (False by default).

---

## Dashboard

```bash
streamlit run src/dashboard.py
```

Opens at `http://localhost:8501`. Shows:
- Flag status (active / paused / rolled back), rollout %, quality scores
- Per-flag quality chart (experimental vs baseline over time)
- Rollout event log (every % change, pause, resume, rollback)
- Live rollout slider — drag to adjust, click Apply
- Pause / Resume buttons
- Audit log table (all changes with actor and reason)

---

## Testing

```bash
# Unit tests (no API required)
python -m pytest tests/ -v

# Manual smoke test — audit log
python src/audit_log.py

# Manual smoke test — SDK (gateway must be running)
python src/sdk.py http://localhost:8000
```

---

## Deploy with Docker

```bash
docker-compose up --build
```

Services:
- `api` — FastAPI gateway on port 8000
- `dashboard` — Streamlit on port 8501

---

## APIs / Secrets

| Variable | Required | Description |
|----------|----------|-------------|
| `OPENAI_API_KEY` | No | Used only if you extend flags to call LLM-based quality scoring |
| `DATABASE_URL` | No | Defaults to `flags.db` in the project root |

---

## Project Structure

```
12-ai-feature-flags/
├── src/
│   ├── flags.py          # Core engine (rollout, quality check, auto-rollback)
│   ├── main.py           # FastAPI REST gateway
│   ├── simulate.py       # Demo: rollout → quality degrades → auto-rollback
│   ├── dashboard.py      # Streamlit management UI  [NEW]
│   ├── audit_log.py      # SQLite audit trail        [NEW]
│   └── sdk.py            # Python client SDK         [NEW]
├── flags.db              # SQLite database (auto-created)
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── .env.example
```
