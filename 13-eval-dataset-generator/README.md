# 📊 Project 13 — Automated Eval Dataset Generator

Mines production LLM logs to automatically surface edge cases, failures, and underrepresented scenarios, then auto-labels them as eval test cases. Includes PII redaction, human review UI, and dataset quality reporting. Run nightly to keep your eval dataset growing automatically.

---

## Architecture

```
Production LLM logs (JSONL)
           │
           ▼
┌──────────────────────────────────────────┐
│  ingester.py — ingest_file()              │
│  • Signal-boosted sampling               │
│    (oversample failures + neg feedback)  │
│  • PII redaction (email, phone, SSN,     │
│    credit card via regex)                │
│  • Store in raw_logs table               │
└──────────────────┬───────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────┐
│  discoverer.py — discover()               │
│  • Embed prompts (text-embedding-3-small)│
│  • UMAP dimensionality reduction         │
│  • HDBSCAN clustering                    │
│  • Surface: cluster representatives,    │
│    outliers, high-error cases            │
└──────────────────┬───────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────┐
│  Auto-label with GPT-4o                  │
│  → eval_cases table (status=pending)    │
└──────────────────┬───────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────┐
│  review_ui.py (Streamlit)                │
│  Card review queue: Approve / Edit /     │
│  Reject each case with keyboard shortcuts│
│  → approved_dataset.jsonl               │
└──────────────────┬───────────────────────┘
                   │
                   ▼
        dataset_stats.py
        Label balance, duplicates,
        length distribution, HTML report
```

---

## Features

**Signal-boosted sampling** oversamples failures and negative feedback — the cases most likely to be valuable eval data get ingested first.

**PII redaction** via regex (emails, phones, credit cards, SSNs) before any data touches the eval dataset. Protects users, satisfies compliance requirements.

**Semantic clustering** with UMAP + HDBSCAN groups similar logs, then surfaces one representative from each cluster plus outliers — ensuring diversity in the generated dataset.

**Human review UI** in `review_ui.py` — one card per case, keyboard shortcuts (A=approve, E=edit, R=reject), progress bar. Reviewed cases go to `approved_dataset.jsonl`.

**Dataset quality report** from `dataset_stats.py` — label distribution chart, duplicate detection, length stats, HTML report.

---

## Setup

```bash
cd 13-eval-dataset-generator
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm   # for NER-based PII redaction

cp .env.example .env
# Add: OPENAI_API_KEY=sk-...
```

---

## How to Run

### Step 1 — Ingest production logs

```bash
python src/ingester.py --source logs/production.jsonl
# Expected JSONL format:
# {"ts": "2026-01-15T10:30:00", "prompt": "...", "response": "...", "feedback": -1, "error": null}
```

### Step 2 — Discover edge cases

```bash
python src/discoverer.py --n-candidates 100
# Clusters logs, surfaces 100 candidate eval cases
# Auto-labels with GPT-4o, saves to eval_gen.db
```

### Step 3 — Human review

```bash
streamlit run src/review_ui.py
# Card-by-card review at http://localhost:8501
# Approved cases saved to approved_dataset.jsonl
```

### Step 4 — Check dataset quality

```bash
python src/dataset_stats.py
# Prints label distribution, flags imbalances, detects near-duplicates
```

---

## Testing

```bash
# Generate synthetic sample logs to test the pipeline
python - <<'EOF'
import json, random
logs = [
    {"ts": "2026-01-01T10:00:00", "prompt": f"User question {i}",
     "response": f"Answer {i}", "feedback": random.choice([-1, 0, 1]), "error": None}
    for i in range(50)
]
with open("logs/sample.jsonl", "w") as f:
    f.writelines(json.dumps(l) + "\n" for l in logs)
EOF

python src/ingester.py --source logs/sample.jsonl
python src/discoverer.py --n-candidates 10
streamlit run src/review_ui.py
```

---

## Schedule as Nightly Cron

```bash
# Add to crontab: run at 2am every night
0 2 * * * cd /path/to/13-eval-dataset-generator && \
  source venv/bin/activate && \
  python src/ingester.py --source /var/log/llm/production.jsonl && \
  python src/discoverer.py --n-candidates 50 --auto-approve-confidence 0.95
```

Or as a GitHub Actions scheduled workflow — see `.github/workflows/` for an example.

---

## Deploy

```bash
docker build -t eval-generator .
docker run \
  -e OPENAI_API_KEY=sk-... \
  -v $(pwd)/logs:/app/logs \
  -v $(pwd)/data:/app/data \
  eval-generator python src/ingester.py --source /app/logs/production.jsonl
```

---

## APIs / Secrets

| Service | Purpose | Cost | Required |
|---------|---------|------|----------|
| OpenAI `text-embedding-3-small` | Prompt embeddings for clustering | $0.02/1M tokens | ✅ Yes |
| OpenAI `gpt-4o` | Auto-labeling candidates | ~$0.01/10 cases | ✅ Yes |

---

## Project Structure

```
13-eval-dataset-generator/
├── src/
│   ├── ingester.py          # Ingest logs, PII redact, signal-boost sampling
│   ├── discoverer.py        # Cluster + surface edge cases, auto-label
│   ├── pii_redactor.py      # Regex + spaCy NER PII redaction
│   ├── review_ui.py         # Streamlit card review queue
│   └── dataset_stats.py     # Dataset quality metrics + HTML report
├── logs/                    # Input production logs
├── data/
│   └── approved_dataset.jsonl  # Output: human-approved eval cases
├── eval_gen.db              # SQLite (auto-created)
├── requirements.txt
├── .env.example
└── README.md
```

---

*Part of the AI Engineering Portfolio — 15 production-grade AI projects*
