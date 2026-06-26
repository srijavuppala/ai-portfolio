# Project 3: Failure Forensics Tool for AI Pipelines

## What You're Building
An observability layer for multi-step AI pipelines that traces every intermediate step, identifies exactly where failures originate, and feeds flagged failures back into a growing eval dataset.

## Phases & Tasks

### Phase 1: Multi-Step Pipeline (Day 1–3)
- [ ] Build 4-step pipeline: Intake → Extraction → Classification → Summarization
- [ ] Each step: typed Pydantic input/output, isolated function
- [ ] Inject realistic failure docs (no-date contracts, multi-currency invoices)

### Phase 2: Tracing Layer (Day 3–6)
- [ ] `Trace` object: unique trace_id, list of Spans, final output, status
- [ ] Decorator-based span instrumentation capturing: input, output, prompt, response, tokens, latency, errors
- [ ] Confidence scoring at each step (LLM self-rates 1–5)
- [ ] JSON trace storage + SQLite index

### Phase 3: Backward Trace Analyzer (Day 6–9)
- [ ] Root cause analysis: walk backward, LLM-as-judge scores each step
- [ ] Failure taxonomy: Extraction Hallucination, Misclassification, Propagation Error, Prompt Failure, Context Loss
- [ ] Evidence chain generation: structured human-readable explanation

### Phase 4: Visual Trace Explorer (Day 9–11)
- [ ] Pipeline node visualization: green/yellow/red color coding
- [ ] Diff view: received vs. produced vs. expected
- [ ] Flagging interface: "bad output" button triggers backward analysis

### Phase 5: Feedback-to-Eval Loop (Day 11–13)
- [ ] Auto-generate eval cases from human flags
- [ ] Regression tracking: re-run accumulated eval dataset
- [ ] Failure analytics dashboard: most common failure types, which step fails most

### Phase 6: Polish (Day 13–14)
- [ ] Demo scenario: 50 docs, 8–10 failures, Loom recording
- [ ] Architecture doc with diagram

## APIs Needed
| API | Purpose | Free Tier? |
|-----|---------|-----------|
| OpenAI API | Pipeline LLM calls + LLM-as-judge | $5 credit |
| (Optional) LangChain | Pipeline orchestration | Free OSS |
| OpenTelemetry | Tracing standard | Free OSS |

## How to Test
```bash
python pipeline.py --doc sample_contract.txt
# Opens trace explorer at http://localhost:8501
# Click "flag as bad" to trigger backward analysis
```

## How to Deploy
1. `docker build -t failure-forensics .`
2. `docker run -e OPENAI_API_KEY=... -p 8501:8501 failure-forensics`
3. Upload documents via UI, view traces, flag failures

## Portfolio Talking Point
"I built a mini-LangSmith that traces AI pipeline steps and reduces mean-time-to-root-cause from hours of manual debugging to seconds of automated diagnosis."
