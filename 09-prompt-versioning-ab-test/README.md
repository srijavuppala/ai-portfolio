# 🧪 Project 9 — Prompt Versioning and A/B Testing Platform

Git-like version control for prompts combined with statistically rigorous A/B testing. Routes traffic between prompt variants using consistent hashing (same user always gets the same variant), runs two-proportion z-tests, auto-declares winners at 95% confidence, and alerts Slack.

---

## Architecture

```
Client request
      │
      │  user_id + experiment_id
      ▼
┌─────────────────────────────────────────────┐
│  experiment.py — assign_variant()            │
│                                             │
│  MD5(experiment_id + user_id) mod 1000      │
│  → deterministic bucket → variant A or B    │
│  (same user always gets same variant)        │
└──────────────────┬──────────────────────────┘
                   │  variant selected
                   ▼
        Load prompt version
        from version_manager.py
                   │
                   ▼
         Call LLM with prompt
                   │
                   ▼
        Record observation
        (score, latency) → SQLite
                   │
                   ▼
┌─────────────────────────────────────────────┐
│  winner_detector.py  (runs after every N)   │
│                                             │
│  Two-proportion z-test                      │
│  z > 1.96 AND n ≥ min_samples?             │
│    → pause loser                            │
│    → log declaration                        │
│    → Slack alert                            │
└─────────────────────────────────────────────┘
                   │
            dashboard.py
        (Streamlit: live stats,
         significance chart,
         winner declarations)
```

---

## Features

**Consistent hashing** ensures the same user always sees the same prompt variant across sessions. No session storage needed — just `user_id + experiment_id`.

**Two-proportion z-test** with manual variance computation (no scipy dependency). Declares significance at the configured confidence level (default 95%).

**Auto-winner detection** in `winner_detector.py` — runs after observations, checks all running experiments, pauses the loser when significance is reached, logs the declaration, and fires a Slack webhook.

**Prompt version registry** in `version_manager.py` — stores prompt content with hash, creation date, and diff between versions. Treat prompts like code commits.

**Streamlit dashboard** shows live win rates, confidence intervals, z-scores, and a winner declaration banner when significance is reached.

---

## Setup

```bash
cd 09-prompt-versioning-ab-test
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Add:
#   OPENAI_API_KEY=sk-...
#   SLACK_WEBHOOK_URL=https://hooks.slack.com/... (optional)
#   MIN_SAMPLE=50
#   CONFIDENCE=0.95
```

---

## How to Run

### Start the API

```bash
uvicorn src.main:app --reload
# API at http://localhost:8000
```

### Create an experiment

```bash
curl -X POST http://localhost:8000/experiments \
  -H "Content-Type: application/json" \
  -d '{
    "name": "summarizer-v1-vs-v2",
    "variants": ["v1.0", "v1.1"],
    "weights": [0.5, 0.5],
    "min_samples": 50
  }'
# Returns: {"experiment_id": "a3b4c5d6"}
```

### Assign a user to a variant

```bash
curl "http://localhost:8000/experiments/a3b4c5d6/assign?user_id=user-123"
# Returns: {"variant": "v1.0"}  (deterministic for this user)
```

### Record an observation

```bash
curl -X POST http://localhost:8000/experiments/a3b4c5d6/observe \
  -d '{"variant": "v1.0", "score": 0.85, "latency_ms": 312}'
```

### Check results

```bash
curl http://localhost:8000/experiments/a3b4c5d6/results
# Returns significance test results and winner if declared
```

### Run winner detection manually

```bash
python src/winner_detector.py
```

### Launch dashboard

```bash
streamlit run src/dashboard.py
```

---

## Testing

```bash
# Simulate 200 observations with a clear winner
python - <<'EOF'
import requests, random

EXP_ID = "your-experiment-id"
BASE = "http://localhost:8000"

for i in range(200):
    user = f"user-{i}"
    r = requests.get(f"{BASE}/experiments/{EXP_ID}/assign?user_id={user}").json()
    variant = r["variant"]
    # v1.1 is slightly better
    score = random.gauss(0.85 if variant == "v1.1" else 0.75, 0.1)
    requests.post(f"{BASE}/experiments/{EXP_ID}/observe",
                  json={"variant": variant, "score": score, "latency_ms": 300})

print(requests.get(f"{BASE}/experiments/{EXP_ID}/results").json())
EOF
```

---

## Deploy

```bash
docker-compose up
# API: http://localhost:8000
# Dashboard: http://localhost:8501
```

Set `OPENAI_API_KEY` and optionally `SLACK_WEBHOOK_URL` as environment variables.

---

## APIs / Secrets

| Service | Purpose | Cost | Required |
|---------|---------|------|----------|
| OpenAI (any model) | Running the prompt variants | Normal API rates | ✅ Yes |
| Slack Incoming Webhooks | Winner notification | Free | ⬜ Optional |

---

## Project Structure

```
09-prompt-versioning-ab-test/
├── src/
│   ├── main.py              # FastAPI: experiments CRUD + observe
│   ├── experiment.py        # Assign variant, record observations, z-test
│   ├── winner_detector.py   # Auto-declare winner, Slack alert
│   ├── version_manager.py   # Prompt version registry + diff
│   ├── store.py             # SQLite schema init
│   └── dashboard.py         # Streamlit live A/B dashboard
├── prompts.db               # SQLite (auto-created)
├── winner_log.db            # Winner declaration log (auto-created)
├── requirements.txt
├── .env.example
└── README.md
```

---

*Part of the AI Engineering Portfolio — 15 production-grade AI projects*
