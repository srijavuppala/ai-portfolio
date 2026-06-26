"""Core router — classify → select model → call → log → async quality verify."""
import os, time, asyncio, sqlite3, hashlib
from pathlib import Path
from openai import AsyncOpenAI
from dotenv import load_dotenv
from models import REGISTRY, Response
from classifier import classify
from quality_verifier import verify_and_maybe_escalate, init_escalations_table

load_dotenv()
_oa = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
DB   = Path(__file__).parent.parent / "router.db"

ROUTING = {"simple": "gpt-4o-mini", "moderate": "gpt-4o-mini", "complex": "gpt-4o"}

def _init_db():
    c = sqlite3.connect(DB)
    c.execute("""CREATE TABLE IF NOT EXISTS requests(
        id INTEGER PRIMARY KEY, ts TEXT, prompt_hash TEXT, tier TEXT,
        model TEXT, in_tok INT, out_tok INT, latency_ms REAL, cost_usd REAL,
        quality_score REAL, escalated INT DEFAULT 0)""")
    c.commit(); c.close()
    init_escalations_table()

_init_db()

async def _call_openai(prompt: str, model_id: str) -> tuple[str, int, int]:
    r = await _oa.chat.completions.create(
        model=model_id, messages=[{"role": "user", "content": prompt}]
    )
    return r.choices[0].message.content, r.usage.prompt_tokens, r.usage.completion_tokens

async def route(prompt: str) -> Response:
    tier = classify(prompt)
    key  = ROUTING[tier]
    cfg  = REGISTRY[key]
    t0   = time.perf_counter()
    text, in_tok, out_tok = await _call_openai(prompt, cfg.model_id)
    ms   = (time.perf_counter() - t0) * 1000
    cost = in_tok * cfg.cost_in + out_tok * cfg.cost_out

    phash = hashlib.md5(prompt.encode()).hexdigest()[:8]
    conn = sqlite3.connect(DB)
    cur  = conn.execute(
        "INSERT INTO requests(ts,prompt_hash,tier,model,in_tok,out_tok,latency_ms,cost_usd) "
        "VALUES(datetime('now'),?,?,?,?,?,?,?)",
        (phash, tier, key, in_tok, out_tok, ms, cost)
    )
    request_id = cur.lastrowid
    conn.commit(); conn.close()

    # Fire quality verification in background — does NOT block the response
    asyncio.create_task(
        verify_and_maybe_escalate(request_id, prompt, text, tier, key)
    )

    return Response(
        text=text, in_tok=in_tok, out_tok=out_tok,
        latency_ms=ms, cost_usd=cost, model=key, tier=tier
    )
