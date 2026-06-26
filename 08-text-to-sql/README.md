# 🗄️ Project 8 — Text-to-SQL Interface with Guardrails

Translates natural language questions into safe, executable SQL. A multi-layer guardrail system blocks every destructive operation before it reaches the database — 100% block rate on INSERT/UPDATE/DELETE/DROP. Includes a Streamlit query interface with schema browser and query history.

---

## Architecture

```
User question (natural language)
        │
        ▼
┌─────────────────────────────────────────┐
│  sql_gen.py                              │
│  Schema introspection → inject into     │
│  GPT-4o prompt → generate SQL           │
└────────────────────┬────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────┐
│  guardrails.py — 2-layer check          │
│  1. sqlparse: stmt type must be SELECT  │
│  2. Regex: block 10 dangerous keywords  │
│  3. Auto-add LIMIT 1000 if missing      │
│                                         │
│  BLOCKED? → return error, log reason   │
│  SAFE?    → continue                   │
└────────────────────┬────────────────────┘
                     │
                     ▼
              Execute on DB
              (SQLite / Postgres)
                     │
                     ▼
           Results + row count
```

---

## Features

**Two-layer guardrails** — sqlparse checks the AST for non-SELECT statements; regex checks for 10 dangerous keywords. Both must pass. A single bypass attempt is blocked by the second layer.

**Schema-aware generation** — `get_schema()` introspects the live database and injects table definitions into the prompt, making generation significantly more accurate than generic SQL models.

**Auto-LIMIT** — any SELECT without a LIMIT clause gets `LIMIT 1000` appended automatically, preventing runaway queries.

**Query explanation** via `explainer.py` — plain English explanation of what the generated SQL does and why it answers the question, plus warnings for missing WHERE clauses or SELECT *.

**Streamlit interface** in `dashboard.py` — schema browser sidebar, NL query input, generated SQL display, results table, query history, and guardrail block log.

---

## Setup

```bash
cd 08-text-to-sql
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Add:
#   OPENAI_API_KEY=sk-...
#   DB_PATH=sample.db
```

---

## How to Run

### Create the sample database and run a query

```bash
python src/text_to_sql.py
# Creates sample.db with customers table
# Output: SQL + results for "Show all customers sorted by purchases"
# Output: blocked message for "Delete all records"
```

### Start the FastAPI service

```bash
python src/main.py
# API at http://localhost:8000
# Docs at http://localhost:8000/docs
```

### Query via API

```bash
# Safe query
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "Which customers spent more than $1000?"}'

# Blocked query
curl -X POST http://localhost:8000/query \
  -d '{"question": "Delete all customers"}'
# Returns: {"blocked": true, "error": "Blocked: only SELECT statements allowed"}
```

### Launch Streamlit interface

```bash
streamlit run src/dashboard.py
# Opens at http://localhost:8501
# Schema browser on left, query box in center, results below
```

---

## Testing

```bash
# Run the demo with built-in test cases
python src/text_to_sql.py

# Test the guardrails directly
python -c "
from src.guardrails import validate_sql, add_limit
print(validate_sql('SELECT * FROM customers'))     # (True, 'OK')
print(validate_sql('DELETE FROM customers'))       # (False, 'Blocked...')
print(add_limit('SELECT id FROM users'))           # SELECT id FROM users LIMIT 1000
"
```

---

## Deploy

### Local SQLite (default)

```bash
docker build -t text-to-sql .
docker run -p 8000:8000 -p 8501:8501 \
  -e OPENAI_API_KEY=sk-... \
  -e DB_PATH=/data/my_database.db \
  -v $(pwd)/data:/data \
  text-to-sql
```

### Railway (with PostgreSQL)

1. Create a Railway project, add PostgreSQL plugin
2. Set `DATABASE_URL` env var (Railway provides this automatically)
3. `railway up`

The code auto-detects `DATABASE_URL` over `DB_PATH` when present.

---

## APIs / Secrets

| Service | Purpose | Cost | Required |
|---------|---------|------|----------|
| OpenAI `gpt-4o` | SQL generation + query explanation | ~$0.01/query | ✅ Yes |

---

## Project Structure

```
08-text-to-sql/
├── src/
│   ├── text_to_sql.py    # Core: schema → generate SQL → guard → execute
│   ├── guardrails.py     # 2-layer SQL safety validation
│   ├── sql_gen.py        # GPT-4o SQL generation with schema injection
│   ├── explainer.py      # Plain-English SQL explanation + warnings
│   ├── dashboard.py      # Streamlit query UI
│   ├── db_setup.py       # Sample database creation
│   └── main.py           # FastAPI endpoint
├── sample.db             # SQLite sample database (auto-created)
├── requirements.txt
├── .env.example
└── README.md
```

---

*Part of the AI Engineering Portfolio — 15 production-grade AI projects*
