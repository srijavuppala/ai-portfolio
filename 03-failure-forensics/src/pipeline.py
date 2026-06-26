"""4-step AI pipeline with full tracing."""
import os, json, time, uuid, sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from openai import OpenAI
from dotenv import load_dotenv

# Lazy import to avoid circular dependency
def _record(trace):
    try:
        from metrics import record_trace
        record_trace(trace)
    except Exception:
        pass  # metrics are best-effort; never fail the pipeline

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
DB = Path(__file__).parent.parent / "traces.db"

@dataclass
class Span:
    name: str; input: str; output: str; prompt: str
    latency_ms: float; confidence: int; error: str = ""

@dataclass
class Trace:
    trace_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    spans: list[Span] = field(default_factory=list)
    final_output: str = ""
    status: str = "pending"

def init_db():
    c = sqlite3.connect(DB)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS traces(
        trace_id TEXT PRIMARY KEY, status TEXT, timestamp TEXT, final_output TEXT);
    CREATE TABLE IF NOT EXISTS spans(
        trace_id TEXT, name TEXT, input TEXT, output TEXT, prompt TEXT,
        latency_ms REAL, confidence INT, error TEXT);
    """)
    c.commit(); c.close()

def llm(system: str, user: str) -> tuple[str, int]:
    r = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"system","content":system},{"role":"user","content":user}],
        temperature=0,
    )
    text = r.choices[0].message.content
    conf = 3
    if "CONFIDENCE:" in text:
        try:
            conf = int(text.split("CONFIDENCE:")[-1].strip()[0])
            text = text.rsplit("CONFIDENCE:",1)[0].strip()
        except: pass
    return text, conf

def run_pipeline(doc: str) -> Trace:
    init_db()
    trace = Trace()

    # Step 1: Extraction
    sys1 = "Extract entities (names, dates, amounts, terms) as JSON. End with CONFIDENCE:N (1-5)."
    t0 = time.perf_counter()
    entities, c1 = llm(sys1, doc)
    trace.spans.append(Span("extraction", doc[:200], entities, sys1, (time.perf_counter()-t0)*1000, c1))

    # Step 2: Classification
    sys2 = "Classify document type: invoice|contract|report|correspondence. Return JSON {type, reason}. End CONFIDENCE:N."
    t0 = time.perf_counter()
    doc_type, c2 = llm(sys2, doc[:500])
    trace.spans.append(Span("classification", doc[:200], doc_type, sys2, (time.perf_counter()-t0)*1000, c2))

    # Step 3: Validation
    sys3 = "Validate the extracted entities are consistent with the source document. Return JSON {valid: bool, issues: []}. CONFIDENCE:N."
    t0 = time.perf_counter()
    validation, c3 = llm(sys3, f"Document:\n{doc}\n\nEntities:\n{entities}")
    trace.spans.append(Span("validation", entities[:200], validation, sys3, (time.perf_counter()-t0)*1000, c3))

    # Step 4: Summary
    sys4 = "Write a structured summary for this document type. Be concise and accurate. CONFIDENCE:N."
    t0 = time.perf_counter()
    summary, c4 = llm(sys4, f"Type: {doc_type}\nEntities: {entities}\nDoc: {doc[:800]}")
    trace.spans.append(Span("summarization", doc_type[:100], summary, sys4, (time.perf_counter()-t0)*1000, c4))

    trace.final_output = summary
    min_conf = min(s.confidence for s in trace.spans)
    trace.status = "success" if min_conf >= 3 else ("degraded" if min_conf >= 2 else "failure")

    # Persist
    c = sqlite3.connect(DB)
    from datetime import datetime
    c.execute("INSERT OR REPLACE INTO traces VALUES(?,?,?,?)",
              (trace.trace_id, trace.status, datetime.now().isoformat(), trace.final_output))
    for s in trace.spans:
        c.execute("INSERT INTO spans VALUES(?,?,?,?,?,?,?,?)",
                  (trace.trace_id, s.name, s.input, s.output, s.prompt, s.latency_ms, s.confidence, s.error))
    c.commit(); c.close()
    _record(trace)  # persist to metrics tables
    return trace
