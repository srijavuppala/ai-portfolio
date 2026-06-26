# 🤖 Project 15 — Agent Orchestration System

A multi-agent platform where a Supervisor agent decomposes complex goals into subtasks, delegates to specialized agents (Research, Code, Write, Data), executes in dependency order, maintains a 3-tier memory system, and gates high-risk actions through a human approval queue.

---

## Architecture

```
User goal (POST /tasks)
        │
        ▼
┌──────────────────────────────────────────────────┐
│  supervisor.py — run_task()                       │
│                                                  │
│  1. Recall similar past episodes (vector search) │
│  2. GPT-4o decomposes goal into 3–5 subtasks    │
│     with specialist assignments + dependencies   │
│  3. Execute in topological order                 │
│                                                  │
│  For each subtask:                               │
│    • Check approval queue (if action.risk=high)  │
│    • Call specialist agent                       │
│    • Store result in working memory              │
│    • Save completed subtask to DB                │
│                                                  │
│  4. Save episode to long-term memory             │
└──────────────────────────────────────────────────┘
          │             │           │
          ▼             ▼           ▼
   agents.py        memory.py    tasks.db
   Specialists:    3-tier:       SQLite:
   • research     • working      • tasks
   • code         • episodic     • subtasks
   • write        • long-term    • approvals
   • data         (ChromaDB)
          │
    tools.py
    Web search,
    Python exec,
    File I/O
```

---

## Agent Specialists

| Agent | Handles | Tools |
|-------|---------|-------|
| `research` | Web search, info gathering | `web_search`, `fetch_url` |
| `code` | Write and run Python | `python_exec`, `read_file`, `write_file` |
| `write` | Documents, reports, summaries | `read_file`, `write_file` |
| `data` | Data analysis, charts | `python_exec`, `read_file` |

---

## Memory System

**Working memory** — in-process dict keyed by `task_id`. Holds current goal, intermediate results. Cleared when task completes.

**Episodic memory** — SQLite table of completed task episodes: goal, subtask chain, outcomes. Recalled by the Supervisor at the start of each new task to inform decomposition.

**Long-term memory** — ChromaDB vector store. Past episodes embedded and searchable by semantic similarity. When a similar goal is submitted, the Supervisor recalls how it was solved before.

---

## Features

**Topological execution** — the Supervisor respects `depends_on` relationships between subtasks. A "write report" subtask won't start until the "research" and "data analysis" subtasks it depends on are complete.

**Human-in-the-loop approval** via `approval_queue.py` — when an agent wants to take a high-risk action (run arbitrary code, write a file, call an external API), it creates an approval request. The Streamlit dashboard shows pending approvals; the agent waits until approved or rejected.

**Task graph visualization** in `task_graph.py` — generates a Mermaid diagram of the task DAG showing subtask names, specialist assignments, and status (pending/running/done/failed) with color coding.

**Memory browser** in `memory.py` — search episodic memory semantically: "when did we research LLM pricing?" retrieves past relevant episodes with their outcomes.

---

## Setup

```bash
cd 15-agent-orchestration
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Add:
#   OPENAI_API_KEY=sk-...
#   TAVILY_API_KEY=...    (web search for research agent, optional)
```

---

## How to Run

### Start the API

```bash
python src/main.py
# API at http://localhost:8000
```

### Submit a task

```bash
curl -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{"goal": "Research the top 3 vector databases, compare their pricing and features, write a recommendation report"}'

# Returns: {"task_id": "a3b4c5d6", "status": "running"}
```

### Check task status

```bash
curl http://localhost:8000/tasks/a3b4c5d6
# Returns subtask list with status, assigned specialist, and output for completed subtasks
```

### Launch the Streamlit dashboard

```bash
streamlit run src/dashboard.py
# - Pending approval queue (Approve / Reject buttons)
# - Active task list with subtask progress
# - Task graph visualization (Mermaid)
# - Episode memory search
```

### View task graph

```bash
python src/task_graph.py --task-id a3b4c5d6
# Prints Mermaid diagram:
# graph TD
#   t1[Research: vector databases] --> t2[Data: compare pricing]
#   t2 --> t3[Write: recommendation report]
```

---

## Testing

```bash
# Simple 2-step task (no approval needed)
curl -X POST http://localhost:8000/tasks \
  -d '{"goal": "Summarize what LangChain is in 3 bullet points"}'

# Complex task with code execution (triggers approval queue)
curl -X POST http://localhost:8000/tasks \
  -d '{"goal": "Analyze the numbers 1 through 100 and find all prime numbers"}'
# → Opens approval request for code execution
# → Approve in dashboard → agent runs Python → returns primes

# Check memory — recall similar past tasks
curl "http://localhost:8000/memory/search?query=vector+database+research"
```

---

## Deploy

### Docker Compose (all services)

```bash
docker-compose up
# API: http://localhost:8000
# Dashboard: http://localhost:8501
```

### Scaling considerations

For production, replace the in-process working memory with Redis, and the Python code executor with a sandboxed Docker container (the `Dockerfile` includes an optional sandbox mode). The approval queue integrates with Slack via webhook for mobile notifications.

---

## APIs / Secrets

| Service | Purpose | Cost | Required |
|---------|---------|------|----------|
| OpenAI `gpt-4o` | Supervisor decomposition + all agents | ~$0.05–0.20/task | ✅ Yes |
| Tavily or Serper | Web search for Research agent | 1000 req/month free | ⬜ Optional |

Without a search API key, the research agent falls back to returning context from memory only.

---

## Project Structure

```
15-agent-orchestration/
├── src/
│   ├── main.py            # FastAPI: submit tasks, check status, search memory
│   ├── supervisor.py      # Decompose goal, execute in dependency order
│   ├── agents.py          # Specialist agents (research, code, write, data)
│   ├── tools.py           # Web search, Python exec, file I/O
│   ├── memory.py          # 3-tier memory: working, episodic, long-term
│   ├── task_graph.py      # Mermaid DAG visualization
│   └── dashboard.py       # Streamlit: approvals, tasks, memory browser
├── tasks.db               # SQLite — tasks, subtasks, approvals (auto-created)
├── chroma_db/             # Long-term vector memory (auto-created)
├── requirements.txt
├── docker-compose.yml
├── .env.example
└── README.md
```

---

*Part of the AI Engineering Portfolio — 15 production-grade AI projects*
