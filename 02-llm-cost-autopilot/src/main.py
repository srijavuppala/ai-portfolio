"""FastAPI service — drop-in OpenAI-compatible endpoint."""
import sqlite3
from pathlib import Path
from fastapi import FastAPI
from pydantic import BaseModel
from router import route

app = FastAPI(title="LLM Cost Autopilot", version="1.0.0")
DB = Path(__file__).parent.parent / "router.db"


class Msg(BaseModel):
    role: str
    content: str


class Req(BaseModel):
    messages: list[Msg]
    model: str = "auto"   # ignored — router decides


@app.post("/v1/chat/completions")
async def complete(req: Req):
    """Drop-in OpenAI-compatible endpoint. Change base_url to point here."""
    prompt = req.messages[-1].content
    resp = await route(prompt)
    return {
        "choices": [{"message": {"role": "assistant", "content": resp.text}}],
        "model": resp.model,
        "tier": resp.tier,
        "usage": {"prompt_tokens": resp.in_tok, "completion_tokens": resp.out_tok},
        "x_cost_usd": resp.cost_usd,
        "x_latency_ms": resp.latency_ms,
    }


@app.get("/v1/stats")
def stats():
    """Per-tier request counts, costs, and latencies."""
    if not DB.exists():
        return {"error": "no data yet"}
    conn = sqlite3.connect(DB)
    rows = conn.execute("""
        SELECT tier, COUNT(*) as n, SUM(cost_usd) as cost, AVG(latency_ms) as lat
        FROM requests GROUP BY tier
    """).fetchall()
    total_cost = conn.execute("SELECT SUM(cost_usd) FROM requests").fetchone()[0] or 0
    max_cost   = conn.execute("SELECT SUM(in_tok+out_tok)*5e-6 FROM requests").fetchone()[0] or 0
    conn.close()
    return {
        "tiers": [{"tier": r[0], "requests": r[1], "cost_usd": round(r[2] or 0, 6),
                   "avg_latency_ms": round(r[3] or 0, 1)} for r in rows],
        "savings_pct": round((1 - total_cost / max_cost) * 100, 1) if max_cost else 0,
    }


@app.get("/v1/savings-report")
def savings_report():
    """Full savings report: breakdown by tier, quality scores, escalation rate."""
    if not DB.exists():
        return {"error": "no data yet"}
    conn = sqlite3.connect(DB)

    total_reqs = conn.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
    total_cost = conn.execute("SELECT SUM(cost_usd) FROM requests").fetchone()[0] or 0
    baseline_cost = conn.execute(
        "SELECT SUM(in_tok+out_tok)*5e-6 FROM requests"
    ).fetchone()[0] or 0
    savings_usd = baseline_cost - total_cost

    tier_breakdown = conn.execute("""
        SELECT tier, model,
               COUNT(*) as requests,
               ROUND(SUM(cost_usd), 6) as cost_usd,
               ROUND(AVG(latency_ms), 1) as avg_latency_ms,
               ROUND(AVG(COALESCE(quality_score, 3.0)), 2) as avg_quality,
               SUM(escalated) as escalations
        FROM requests GROUP BY tier, model ORDER BY tier
    """).fetchall()
    cols = ["tier", "model", "requests", "cost_usd", "avg_latency_ms", "avg_quality", "escalations"]

    escalation_rate = conn.execute(
        "SELECT ROUND(100.0*SUM(escalated)/COUNT(*), 1) FROM requests"
    ).fetchone()[0] or 0

    avg_quality = conn.execute(
        "SELECT ROUND(AVG(COALESCE(quality_score, 3.0)), 2) FROM requests"
    ).fetchone()[0] or 0

    conn.close()
    return {
        "summary": {
            "total_requests": total_reqs,
            "total_cost_usd": round(total_cost, 6),
            "baseline_cost_usd": round(baseline_cost, 6),
            "savings_usd": round(savings_usd, 6),
            "savings_pct": round((savings_usd / baseline_cost * 100), 1) if baseline_cost else 0,
            "avg_quality_score": avg_quality,
            "escalation_rate_pct": escalation_rate,
        },
        "tier_breakdown": [dict(zip(cols, r)) for r in tier_breakdown],
    }


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
