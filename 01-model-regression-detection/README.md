# 🔬 Project 1 — LLM Regression Detection System

A production-grade CI/CD pipeline that automatically catches prompt regressions before they ship. Every prompt change triggers an eval run, scores outputs with LLM-as-judge, detects quality drift over time, generates an HTML diff report, and blocks merges when regressions are found.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        GitHub Actions CI                         │
│  PR touches /prompts/** ──► triggers eval.yml workflow          │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                      eval_runner.py                              │
│                                                                  │
│  1. Load golden_dataset.json (10 labeled test cases)            │
│  2. Run classifier.py in parallel batches (5 at a time)         │
│  3. Run LLM-as-judge scoring (judge.py) — GPT-4o scores 1–5    │
│  4. Diff against previous run from SQLite                       │
│  5. Detect drift over last 7 runs (drift_detector.py)           │
│  6. Generate HTML report (report.py)                            │
│  7. Alert Slack (alerting.py)                                   │
│  8. Exit 1 → block merge if FAIL                               │
└──────┬──────────┬──────────┬───────────┬────────────────────────┘
       │          │          │           │
       ▼          ▼          ▼           ▼
  SQLite DB   HTML Report  Slack Alert  Drift Chart
  (runs +    (reports/)   webhook      (ASCII + DB)
  case_results)
```

### Key Components

| File | Role |
|------|------|
| `src/eval_runner.py` | Orchestrates the full eval pipeline |
| `src/classifier.py` | Async email classifier using versioned YAML prompts |
| `src/judge.py` | LLM-as-judge: GPT-4o scores outputs 1–5 |
| `src/drift_detector.py` | 7-run moving average drift detection |
| `src/report.py` | Generates self-contained HTML diff report |
| `src/alerting.py` | Slack webhook alerts (PASS/WARN/FAIL) |
| `src/dashboard.py` | Streamlit dashboard for historical trends |
| `prompts/v1.0.yaml` | Prompt version 1 (baseline) |
| `prompts/v1.1.yaml` | Prompt version 2 (experimental) |
| `golden_dataset.json` | 10 hand-labeled eval cases |
| `eval_results.db` | SQLite: runs + per-case results with judge scores |

---

## Features

### ✅ Exact-match evaluation
Compares predicted category against ground truth across 10 golden test cases covering easy, medium, hard, and edge cases.

### 🧑‍⚖️ LLM-as-judge scoring
Beyond exact match, GPT-4o-mini scores every output 1–5 for quality, catching degradation that label-match misses (e.g. correct category, wrong summary tone).

### 📉 Drift detection
Tracks a 7-run moving average of both pass rate and judge score. Fires a WARN alert if the MA drops ≥5% from peak — catches gradual regressions invisible to single-run comparison.

```
Pass rate trend for v1.0 (last 5 runs)
───────────────────────────────────────────────────────
  2026-06-20 14:01  [██████████████████████████████] 100% J:4.8
  2026-06-21 09:14  [█████████████████████████████░] 96%  J:4.6
  2026-06-22 11:30  [████████████████████████████░░] 93%  J:4.3
  2026-06-24 08:55  [███████████████████████████░░░] 90%  J:4.1
  2026-06-25 17:22  [██████████████████████████░░░░] 86%  J:3.8

[DRIFT WARN] Prompt v1.0
  Pass rate MA: 93.0%  (peak: 100.0%, drop: 7.0%)
  Judge score MA: 4.32/5  (peak: 4.80/5, drop: 0.48)
```

### 📊 HTML diff report
Self-contained HTML report generated after every run — color-coded rows for regressions (red) and improvements (green), judge score badges, summary stats.

### 🔔 Slack alerting
Real-time Slack messages on PASS/WARN/FAIL with deltas, regression lists, and a link to the HTML report artifact.

### 📺 Streamlit dashboard
Historical pass rate charts, run comparison, and per-case drill-down.

---

## Setup

### Prerequisites
- Python 3.11+
- OpenAI API key
- (Optional) Slack Incoming Webhook URL

### Local setup

```bash
cd 01-model-regression-detection

# Create virtual environment
python3 -m venv venv && source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env:
#   OPENAI_API_KEY=sk-...
#   SLACK_WEBHOOK_URL=https://hooks.slack.com/... (optional)
#   EVAL_MODEL=gpt-4o-mini
```

---

## How to Run

### Run a single eval

```bash
python src/eval_runner.py          # uses prompt v1.0
python src/eval_runner.py v1.1     # test a specific prompt version
```

**Output:**
```
Running LLM-as-judge scoring...
==================================================
Run: v1.0_20260626_142301 | Status: PASS
Pass rate: 90.0% (9/10) | Delta: +10.0%
Avg judge score: 4.40/5.0
Regressions: none | Improvements: ['edge-003']
Avg latency: 823ms | Cost: $0.0014
Report written → reports/v1.0_20260626_142301.html
```

### View the HTML report

```bash
open reports/v1.0_*.html   # macOS
# or open in any browser
```

### Check drift trends

```bash
python src/drift_detector.py v1.0
```

### Launch Streamlit dashboard

```bash
streamlit run src/dashboard.py
# Opens at http://localhost:8501
```

### Compare two prompt versions

```bash
python src/eval_runner.py v1.0   # baseline
python src/eval_runner.py v1.1   # candidate
# Diff is automatically computed and shown
```

---

## Testing

### Run the full eval suite

```bash
python src/eval_runner.py
```

Expected pass rate on `golden_dataset.json`: ≥80% (10 cases, 3 are hard edge cases by design).

### Simulate a regression

Edit `prompts/v1.0.yaml` to use a weaker system prompt, then re-run. You should see:
- Status changes to WARN or FAIL
- Slack alert fires (if webhook configured)
- Regressions list populated

### Test drift detection manually

```bash
# Run eval 3+ times, then check trend
python src/drift_detector.py v1.0
```

### Unit test the judge

```bash
python -c "
import asyncio
from src.judge import judge_case
r = asyncio.run(judge_case(
    email='Please refund my order #1234.',
    expected='billing',
    predicted='billing',
    summary='Customer requests order refund.'
))
print(r)
"
```

---

## GitHub Actions CI/CD

### How it works

1. Developer edits a prompt file under `prompts/`
2. Pushes PR to GitHub
3. GitHub Actions triggers `.github/workflows/eval.yml`
4. Eval runs against golden dataset
5. If regressions found → workflow exits 1 → PR is blocked
6. HTML report is uploaded as a build artifact
7. Slack alert is sent with pass rate and regression list

### Setup

Add these secrets in **GitHub → Settings → Secrets and variables → Actions**:

| Secret | Value |
|--------|-------|
| `OPENAI_API_KEY` | Your OpenAI API key |
| `SLACK_WEBHOOK_URL` | Slack incoming webhook (optional) |

### Workflow file

See `.github/workflows/eval.yml`. It triggers on:
- Push to any branch that modifies `prompts/**`
- Pull requests modifying `prompts/**`

---

## Deployment

### Option A: GitHub Actions only (recommended for CI)

Push to GitHub and add secrets — no server needed. The eval runs in Actions' free tier (2000 min/month for public repos).

### Option B: Docker + cron

```bash
docker build -t regression-detector .
docker run -e OPENAI_API_KEY=sk-... regression-detector
```

For scheduled nightly evals, add to crontab:
```
0 2 * * * docker run -e OPENAI_API_KEY=sk-... regression-detector python src/eval_runner.py
```

### Option C: Streamlit Cloud (dashboard)

1. Push to GitHub
2. Go to [share.streamlit.io](https://share.streamlit.io)
3. Connect repo, set `src/dashboard.py` as main file
4. Add `OPENAI_API_KEY` in secrets

---

## API / Secrets Needed

| Service | Purpose | Cost | Required |
|---------|---------|------|----------|
| OpenAI `gpt-4o-mini` | Email classifier | ~$0.001/eval run | ✅ Yes |
| OpenAI `gpt-4o-mini` | LLM-as-judge scoring | ~$0.001/eval run | ✅ Yes |
| Slack Webhooks | Alerts | Free | ⬜ Optional |
| GitHub Actions | CI/CD | Free (public repo) | ⬜ Optional |

**Total cost per run: ~$0.002** (10 cases × classifier + judge)

---

## Project Structure

```
01-model-regression-detection/
├── src/
│   ├── eval_runner.py      # Main orchestrator
│   ├── classifier.py       # Email classifier
│   ├── judge.py            # LLM-as-judge scoring
│   ├── drift_detector.py   # 7-run moving average drift
│   ├── report.py           # HTML report generator
│   ├── alerting.py         # Slack alerts
│   └── dashboard.py        # Streamlit UI
├── prompts/
│   ├── v1.0.yaml           # Baseline prompt
│   └── v1.1.yaml           # Experimental prompt
├── .github/
│   └── workflows/
│       └── eval.yml        # GitHub Actions CI
├── reports/                # Auto-generated HTML reports
├── golden_dataset.json     # 10 labeled test cases
├── eval_results.db         # SQLite results store
├── requirements.txt
├── .env.example
└── README.md
```

---

## What makes this portfolio-worthy

- **Real CI/CD integration** — not a script, a system that blocks PRs
- **LLM-as-judge** — evaluation quality beyond exact-match accuracy
- **Drift detection** — catches slow regressions before they become incidents  
- **HTML diff reports** — shareable artifacts, not just terminal output
- **Versioned prompts** — treats prompts as code with rollback support
- **Cost tracking** — every run logs token usage and $ cost to SQLite

---

*Part of the AI Engineering Portfolio — 15 production-grade AI projects*
