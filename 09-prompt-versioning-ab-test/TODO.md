# Project 9: Prompt Versioning and A/B Testing Platform

## What You're Building
A platform treating prompts as versioned artifacts, supporting multi-variant traffic splitting, statistical significance testing, and automated winner declaration.

## Phases & Tasks

### Phase 1: Prompt Version Registry (Day 1–3)
- [ ] Prompt store: version ID, timestamp, author, system prompt, few-shot examples, template variables
- [ ] Git-like diff between versions
- [ ] Active version management: rollback = flip active pointer (no code deploy)
- [ ] Audit log: every activation/deactivation with who + why

### Phase 2: Traffic Splitting (Day 3–6)
- [ ] Experiment config: variants, traffic weights, target metrics, min sample size, confidence level
- [ ] Consistent hashing: same user always sees same variant
- [ ] Feature flag integration: pause/resume experiments without code changes
- [ ] Multi-armed bandit option: dynamic traffic reallocation toward winning variant

### Phase 3: Metrics Collection (Day 6–9)
- [ ] Custom metric framework: define any metric (latency, quality score, user thumbs up/down)
- [ ] LLM-as-judge scoring per response
- [ ] Funnel metrics: impression → completion → user action
- [ ] Real-time metric streaming to dashboard

### Phase 4: Statistical Analysis (Day 9–11)
- [ ] Two-proportion z-test for binary metrics
- [ ] Welch's t-test for continuous metrics
- [ ] Live progress: sample size toward significance target, time series of metric values
- [ ] Winner declaration: auto-promote after 95% confidence + 24-hour hold

### Phase 5: API & Dashboard (Day 11–13)
- [ ] FastAPI endpoints: create experiment, get results, promote winner
- [ ] Streamlit dashboard: experiment list, live metrics, winner status
- [ ] Notification: Slack alert when winner declared

### Phase 6: Polish (Day 13–14)
- [ ] Demo: run 2 prompt variants, accumulate results, see winner declared
- [ ] README positioning as "infrastructure, not a toy"

## APIs Needed
| API | Purpose | Free Tier? |
|-----|---------|-----------|
| OpenAI (any model) | Serving prompt variants | $5 credit |
| OpenAI GPT-4o | LLM-as-judge scoring | $5 credit |
| Slack Webhooks | Winner notifications | Free |
| SQLite / PostgreSQL | Experiment + results storage | Free |

## How to Test
```bash
# Create experiment
curl -X POST http://localhost:8000/experiments \
  -d '{"name": "summary-style", "variants": ["v1.0", "v1.1"], "weights": [50, 50]}'

# Send requests (auto-split)
curl http://localhost:8000/complete -d '{"prompt": "Summarize this article..."}'

# Check results
curl http://localhost:8000/experiments/summary-style/results
```

## How to Deploy
1. `docker-compose up` (API + PostgreSQL + Redis)
2. Integrate into your LLM service by pointing at this router
3. View dashboard at `http://localhost:8501`

## Portfolio Talking Point
"I built GitOps for prompts — version control, traffic splitting, and statistical significance testing so teams stop guessing which prompt is better."
