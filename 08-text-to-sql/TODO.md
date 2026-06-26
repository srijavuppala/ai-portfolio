# Project 8: Text-to-SQL Interface with Guardrails and Hallucination Detection

## What You're Building
A natural language → SQL interface with safety guardrails blocking destructive operations, hallucination detection validating queries actually answer the question, and confidence scoring.

## Phases & Tasks

### Phase 1: Schema Context Builder (Day 1–3)
- [ ] Schema introspection: extract tables, columns, types, relationships, sample data
- [ ] Schema embeddings for relevance filtering (large DB: only include relevant tables)
- [ ] Few-shot prompt builder: 3–5 question-to-SQL examples specific to schema
- [ ] Ambiguity detector: multiple valid interpretations → ask for clarification

### Phase 2: SQL Generation (Day 3–5)
- [ ] Chain-of-thought SQL generation: LLM explains reasoning then writes SQL
- [ ] Syntax validation: parse generated SQL before execution (sqlparse library)
- [ ] Back-translation check: re-translate SQL to plain English, compare to original question

### Phase 3: Safety Guardrails (Day 5–7)
- [ ] Allowlist: only SELECT statements (block INSERT, UPDATE, DELETE, DROP, TRUNCATE)
- [ ] Row limit enforcement: auto-add LIMIT 1000
- [ ] Rate limiting per user
- [ ] Audit log: every query attempted (safe or blocked)

### Phase 4: Hallucination Detection & Validation (Day 7–10)
- [ ] Multi-query validation: generate 2 SQL approaches independently, compare results
- [ ] Confidence scoring: syntax validity + back-translation match + multi-query agreement
- [ ] Result validation: does result shape match what question expects?
- [ ] Discrepancy flag: if two approaches disagree, present both with explanation

### Phase 5: API & UI (Day 10–12)
- [ ] FastAPI `POST /query` accepting natural language
- [ ] Streamlit UI: question input → SQL shown → results table → confidence score
- [ ] "Explain this SQL" feature for transparency

### Phase 6: Polish (Day 12–14)
- [ ] Test on Chinook or Northwind sample database
- [ ] Accuracy report: % correctly translated, % dangerous queries blocked

## APIs Needed
| API | Purpose | Free Tier? |
|-----|---------|-----------|
| OpenAI GPT-4o | SQL generation + validation | $5 credit |
| SQLite / PostgreSQL | Target database | Free |
| sqlparse (Python) | SQL parsing/validation | Free OSS |

## How to Test
```bash
# Start with sample database
python setup_db.py --sample chinook

# Query
curl -X POST http://localhost:8000/query \
  -d '{"question": "Show me top 5 customers by total purchases"}'

# Test guardrails
curl -X POST http://localhost:8000/query \
  -d '{"question": "Delete all records from customers table"}'
# Should return: {"error": "Destructive operation blocked"}
```

## How to Deploy
- **Local**: `docker-compose up` with SQLite
- **Cloud**: Railway or Fly.io with PostgreSQL add-on
- Env vars: `OPENAI_API_KEY`, `DATABASE_URL`

## Portfolio Talking Point
"I built a text-to-SQL system that blocks 100% of destructive operations and validates translations via multi-query agreement — because getting the right answer matters less than not destroying data."
