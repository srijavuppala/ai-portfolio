"""Run demo documents through the pipeline."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from pipeline import run_pipeline

docs = [
    ("invoice.txt", (Path(__file__).parent.parent / "sample_docs/invoice.txt").read_text()),
    ("ambiguous.txt", (Path(__file__).parent.parent / "sample_docs/ambiguous.txt").read_text()),
    ("minimal", "Pay $100. John."),
]

for name, doc in docs:
    trace = run_pipeline(doc)
    confs = [s.confidence for s in trace.spans]
    print(f"[{trace.status.upper():8}] {name} | trace={trace.trace_id} | confidences={confs}")
    if trace.status != "success":
        print(f"         → Low confidence spans: {[s.name for s in trace.spans if s.confidence < 3]}")
