"""
FastAPI arbitration service.

Endpoints:
    POST /arbitrate   — run 3 critics + synthesis, persist to history
    GET  /history     — last N arbitration results
    GET  /stats       — aggregate score statistics
    GET  /health      — liveness check
"""
from fastapi import FastAPI, Query
from pydantic import BaseModel

app = FastAPI(
    title="LLM Output Arbitration System",
    description="Three-critic confidence-weighted verdict engine for LLM outputs.",
    version="1.0.0",
)


class ArbitrateRequest(BaseModel):
    question: str
    output: str


@app.post("/arbitrate", summary="Run arbitration on an LLM output")
def run_arbitration(req: ArbitrateRequest):
    """
    Submit a question and an LLM-generated answer for arbitration.

    Three critics (accuracy, logic, completeness) run in parallel.
    Their scores are confidence-weighted and synthesised into a final
    verdict: APPROVED | REVIEW | REJECTED.

    The result is automatically saved to the history store.
    """
    from arbitrator import arbitrate
    from history import save_arbitration

    result = arbitrate(req.question, req.output)
    # Attach question/output so save_arbitration can store them
    result["question"] = req.question
    result["output"]   = req.output
    row_id = save_arbitration(result)
    result["history_id"] = row_id
    return result


@app.get("/history", summary="Recent arbitration results")
def get_history(n: int = Query(default=20, ge=1, le=200)):
    """Return the last N arbitration records from the history store."""
    from history import get_recent
    return get_recent(n)


@app.get("/stats", summary="Aggregate arbitration statistics")
def get_stats():
    """
    Return aggregate statistics: average scores by dimension,
    consensus rate, and verdict distribution.
    """
    from history import get_stats
    return get_stats()


@app.get("/health", summary="Liveness check")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
