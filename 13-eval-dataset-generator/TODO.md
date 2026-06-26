# Project 13: Automated Eval Dataset Generator from Production Logs

## What You're Building
A system that mines production LLM logs, identifies interesting/edge-case/failure interactions, and auto-converts them into labeled eval test cases — building a self-growing, production-representative eval dataset.

## Phases & Tasks

### Phase 1: Log Collection (Day 1–3)
- [ ] Log schema: timestamp, user_id, model, prompt, response, latency, feedback, error_status
- [ ] Log ingestion pipeline: tail from file, read from DB, or consume from Kafka
- [ ] PII redaction: regex + NER-based scrubbing before storage
- [ ] 3 sampling strategies: uniform random, stratified, signal-boosted (oversample failures/negative feedback)

### Phase 2: Interesting Interaction Detection (Day 3–6)
- [ ] Clustering: embed all prompts, UMAP for dimensionality reduction, HDBSCAN for clusters
- [ ] Novelty scoring: how different is this from existing test cases?
- [ ] Failure detection: user gave thumbs down, retry occurred, error in response
- [ ] Edge case detection: high token count, unusual language mix, ambiguous intent
- [ ] Prioritization score combining novelty + failure signal + coverage gap

### Phase 3: Auto-Labeling (Day 6–9)
- [ ] GPT-4o as judge: generate expected output for each candidate
- [ ] Confidence scoring for auto-labels (flag low-confidence for human review)
- [ ] Failure categorization: hallucination, refusal, incomplete, off-topic, format error
- [ ] Human review queue: Streamlit UI to approve/edit/reject auto-labels

### Phase 4: Dataset Management (Day 9–11)
- [ ] Deduplication: skip if cosine similarity > 0.92 vs. existing test cases
- [ ] Coverage metrics: which clusters are well-represented? which need more examples?
- [ ] Versioned dataset export: JSON + CSV, with changelog
- [ ] Integration with eval harness (Project 1 or standalone)

### Phase 5: Eval Runner & Regression Tracker (Day 11–13)
- [ ] Run full dataset against current model
- [ ] Track which known-failure cases are still failing vs. fixed
- [ ] Trend line: "known issues resolved" over time
- [ ] PR-blocking eval: if new code makes a previously-passing case fail, block

### Phase 6: Polish (Day 13–14)
- [ ] Demo: process 1000 production logs, show dataset growing with interesting cases surfaced
- [ ] Headline: "Generated X test cases across Y categories with Z% auto-label accuracy"

## APIs Needed
| API | Purpose | Free Tier? |
|-----|---------|-----------|
| OpenAI text-embedding-3-small | Prompt embeddings for clustering | $0.02/1M tokens |
| OpenAI GPT-4o | Auto-labeling + quality judgment | $5 credit |
| UMAP + HDBSCAN (Python) | Clustering | Free OSS |
| spaCy | NER for PII redaction | Free OSS |

## How to Test
```bash
# Feed sample production logs
python ingest_logs.py --source logs/production_sample.jsonl

# Run discovery
python discover.py --n-candidates 200

# Review auto-labeled cases
streamlit run review_ui.py
# Approve/edit/reject in UI

# Export dataset
python export.py --output eval_dataset_v2.json
```

## How to Deploy
- **Local pipeline**: run as nightly cron job
- **Cloud**: AWS Lambda or GitHub Actions on a schedule
- Env: `OPENAI_API_KEY`, `LOG_SOURCE` (file path or DB URL)

## Portfolio Talking Point
"The hardest part of AI evaluation isn't the harness — it's the dataset. I built a system that mines production logs and self-generates test cases, growing an eval dataset automatically without manual curation."
