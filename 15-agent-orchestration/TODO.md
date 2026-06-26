# Project 15: Agent Orchestration System with Tool Use, Memory, and Human-in-the-Loop

## What You're Building
A multi-agent orchestration platform where a supervisor decomposes tasks, delegates to specialized tool-using agents, maintains persistent memory, and escalates to humans when needed — with full observability.

## Phases & Tasks

### Phase 1: Supervisor Agent (Day 1–3)
- [ ] Task decomposition: supervisor takes complex task → ordered list of subtasks with dependencies
- [ ] Specialist registry: Research Agent (web search + summarize), Code Agent (write + execute code), Data Agent (SQL + analysis), Write Agent (drafting)
- [ ] Tool registry: each tool has name, description, input/output schema, cost estimate
- [ ] Execution plan validation: check for circular dependencies, missing inputs

### Phase 2: Specialist Agents (Day 3–7)
- [ ] Research Agent: web search, URL fetch, source credibility scoring, citation extraction
- [ ] Code Agent: write code, execute in sandbox (Docker), capture output, debug on failure
- [ ] Data Agent: generate SQL, execute against DB, interpret results
- [ ] Write Agent: draft content, apply style guide, check completeness
- [ ] Each agent: input → chain-of-thought → tool calls → typed output

### Phase 3: Memory System (Day 7–9)
- [ ] Working memory: Redis - current task state, intermediate outputs (cleared per session)
- [ ] Episodic memory: PostgreSQL - past task completions with outcomes
- [ ] Long-term memory: ChromaDB - facts, preferences, learned context (persists forever)
- [ ] Memory retrieval: relevant past episodes retrieved automatically at task start

### Phase 4: Human-in-the-Loop (Day 9–11)
- [ ] Escalation triggers: confidence < threshold, irreversible action, user-configured checkpoints
- [ ] Approval queue: pause execution, package context, notify reviewer
- [ ] Review UI: show task plan, completed steps, proposed next action → approve/reject/modify
- [ ] Audit trail: every escalation, human decision, and outcome

### Phase 5: Observability (Day 11–13)
- [ ] Full trace per task: all agent calls, tool uses, memory reads/writes, decisions
- [ ] Trace explorer UI: interactive tree of agent decisions
- [ ] Cost tracking: token usage and cost per task, per agent, per tool
- [ ] Performance analytics: task completion rate, avg time, human intervention rate

### Phase 6: Polish (Day 13–14)
- [ ] Showcase scenario: complex multi-step research + code + write task
- [ ] Docker-compose: API + Redis + PostgreSQL + ChromaDB + Celery workers + UI
- [ ] End-to-end tests for task decomposition, memory retrieval, escalation flow

## APIs Needed
| API | Purpose | Free Tier? |
|-----|---------|-----------|
| OpenAI GPT-4o | Supervisor + specialist agents | $5 credit |
| Anthropic Claude (optional) | Specialist agents | $5 credit |
| Tavily or Serper | Web search for Research Agent | 1000 req/month free |
| Redis | Working memory | Free OSS |
| PostgreSQL | Episodic memory + state | Free OSS |
| ChromaDB | Long-term vector memory | Free OSS |
| Docker | Code execution sandbox | Free OSS |
| LangGraph | Agent graph orchestration | Free OSS |

## How to Test
```bash
# Start system
docker-compose up

# Submit a complex task
curl -X POST http://localhost:8000/tasks \
  -d '{"goal": "Research the top 3 LLM providers, compare pricing, write a recommendation report, and generate a Python cost calculator"}'

# Watch it decompose: Research → Analyze → Write → Code
# Human approval required before executing code

# Check trace
curl http://localhost:8000/tasks/{id}/trace
```

## How to Deploy
1. `docker-compose up -d` (all services)
2. Set: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `TAVILY_API_KEY`
3. Access UI at `http://localhost:3000`
4. Scale workers: `docker-compose scale celery-worker=3`

## Portfolio Talking Point
"I built a multi-agent system where a supervisor decomposes tasks, delegates to specialists with persistent memory, and knows when to stop and ask a human — full observability into every decision the agents make."
