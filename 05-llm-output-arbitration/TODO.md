# Project 5: LLM Output Arbitration System

## What You're Building
A multi-agent pipeline that routes LLM outputs to multiple competing critic models, synthesizes their critiques into a confidence-scored verdict with actionable callouts.

## Phases & Tasks

### Phase 1: Critic Agent Architecture (Day 1–3)
- [ ] Define 3 critic roles: Factual Accuracy, Logical Consistency, Completeness
- [ ] Structured critique Pydantic model: score (1–5), issues list, confidence
- [ ] Use `instructor` library for type-safe structured outputs
- [ ] Assign different models to different critics (GPT-4o, Claude, Llama)

### Phase 2: LangGraph Orchestration (Day 3–6)
- [ ] LangGraph state graph: input parsing → parallel critic dispatch → synthesis
- [ ] Parallel execution of all 3 critics
- [ ] Synthesis node: weighted aggregate, detect disagreements
- [ ] Final verdict: overall confidence score + ranked issue list

### Phase 3: Verdict Synthesis Engine (Day 6–9)
- [ ] Weighting logic: severity × critic confidence
- [ ] Disagreement handler: flag cross-model disagreements as highest-value signal
- [ ] Auto-escalation: if overall confidence < threshold, flag for human review

### Phase 4: Storage & API (Day 9–11)
- [ ] SQLite audit trail per arbitration
- [ ] FastAPI `POST /arbitrate` endpoint
- [ ] `GET /arbitrations/{id}` for full audit trail

### Phase 5: Visualization (Day 11–13)
- [ ] Inline annotation view with color-coded issue markers
- [ ] Side-by-side critic comparison panel (agreements green, disagreements orange)
- [ ] Streamlit or React frontend

### Phase 6: Polish (Day 13–14)
- [ ] Demo with 20+ example outputs of varying quality
- [ ] README explaining why multi-model critique > single-model critique

## APIs Needed
| API | Purpose | Free Tier? |
|-----|---------|-----------|
| OpenAI API (GPT-4o) | Accuracy critic | $5 credit |
| Anthropic API (Claude Sonnet) | Logic critic | $5 credit |
| Ollama (Llama) | Completeness critic | Free (local) |
| LangGraph | Agent orchestration | Free OSS |
| instructor | Structured outputs | Free OSS |

## How to Test
```bash
curl -X POST http://localhost:8000/arbitrate \
  -d '{"output": "The capital of France is Berlin.", "question": "What is the capital of France?"}'
# Returns verdict with issues flagged by accuracy critic
```

## How to Deploy
1. `docker-compose up` (API + Redis for state)
2. Set env: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`
3. Send any LLM output to `/arbitrate`

## Portfolio Talking Point
"Instead of building a system that generates answers, I built one that catches bad answers — using multi-model critique where disagreements between models are the primary quality signal."
