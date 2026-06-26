# Project 2: LLM Cost Autopilot

## What You're Building
An intelligent routing layer that analyzes each request's complexity, routes to the cheapest capable model, and validates routing quality with an async verification loop.

## Phases & Tasks

### Phase 1: Unified Model Interface (Day 1–3)
- [ ] `ModelConfig` dataclass: provider, model ID, cost/token, latency, quality tier
- [ ] Populate registry: GPT-4o, GPT-4o-mini, Claude Sonnet, Claude Haiku, Llama (Ollama)
- [ ] `send_request()` abstraction returning standardized Response object

### Phase 2: Complexity Classifier (Day 3–6)
- [ ] Define 3 tiers: Simple / Moderate / Complex
- [ ] Build 200+ labeled prompt dataset
- [ ] Train scikit-learn classifier (logistic regression or random forest), target >80% accuracy
- [ ] Routing YAML: Tier 1 → Haiku/Llama, Tier 2 → GPT-4o-mini, Tier 3 → GPT-4o

### Phase 3: Async Quality Verification (Day 6–9)
- [ ] Per-use-case quality thresholds
- [ ] Async verifier: compare cheap model output vs GPT-4o, score agreement
- [ ] Auto-escalation on routing failure (log cost delta + quality gap)
- [ ] Weekly classifier retraining from failure feedback

### Phase 4: Logging & Cost Dashboard (Day 9–11)
- [ ] SQLite logging: timestamp, prompt hash, tier, model, cost, latency, quality score
- [ ] Streamlit/Grafana dashboard: cost per day, routing distribution, quality scores
- [ ] "Money shot" metric: % cost saved vs all-GPT-4o baseline

### Phase 5: FastAPI Service (Day 11–13)
- [ ] `POST /v1/completions` — transparent routing (user doesn't choose model)
- [ ] `GET /v1/models`, `GET /v1/stats`, `PUT /v1/routing-config`
- [ ] Docker-compose: API + background verifier + SQLite

### Phase 6: Polish (Day 13–14)
- [ ] Load test: 500–1000 diverse prompts, generate cost savings report
- [ ] Case study writeup with headline number

## APIs Needed
| API | Purpose | Free Tier? |
|-----|---------|-----------|
| OpenAI API | GPT-4o, GPT-4o-mini calls | $5 credit |
| Anthropic API | Claude Sonnet, Haiku calls | $5 credit |
| Ollama (local) | Llama model | Free (local) |

## How to Test
```bash
docker-compose up
curl -X POST http://localhost:8000/v1/completions \
  -H "Content-Type: application/json" \
  -d '{"messages": [{"role": "user", "content": "What is 2+2?"}]}'
# Check x-routed-model header to see which model was selected
```

## How to Deploy
1. `docker-compose up -d`
2. Set env vars: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`
3. Point your app at `http://localhost:8000` instead of OpenAI
4. View dashboard at `http://localhost:8501`

## Portfolio Talking Point
"I built a router that reduced LLM API costs by 60%+ by classifying request complexity and routing to cheaper models, with async quality verification to catch routing failures."
