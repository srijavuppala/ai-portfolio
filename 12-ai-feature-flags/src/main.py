"""FastAPI feature flag service."""
import os
from fastapi import FastAPI
from pydantic import BaseModel
from flags import create_flag, evaluate, record, update_rollout, get_stats
from dotenv import load_dotenv
load_dotenv()

app = FastAPI(title="AI Feature Flag System")

class FlagReq(BaseModel):
    key: str; rollout_pct: float = 0; quality_threshold: float = 0.85; shadow_mode: bool = False
class ObsReq(BaseModel):
    flag_key: str; variant: str; user_id: str; quality_score: float; latency_ms: float = 0
class RolloutReq(BaseModel):
    pct: float; reason: str = "manual"

@app.post("/flags")
def new_flag(req: FlagReq): return create_flag(req.key, req.rollout_pct, req.quality_threshold, req.shadow_mode)

@app.get("/flags/{key}/evaluate")
def eval_flag(key: str, user_id: str = "anonymous"): return {"variant": evaluate(key, user_id)}

@app.post("/flags/{key}/observe")
def observe(key: str, req: ObsReq): record(key, req.variant, req.user_id, req.quality_score, req.latency_ms); return {"recorded": True}

@app.put("/flags/{key}/rollout")
def rollout(key: str, req: RolloutReq): update_rollout(key, req.pct, req.reason); return {"updated": req.pct}

@app.get("/flags/{key}/stats")
def stats(key: str): return get_stats(key)

if __name__ == "__main__":
    import uvicorn; uvicorn.run(app, host="0.0.0.0", port=8000)
