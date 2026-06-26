"""Drop-in OpenAI-compatible proxy with semantic caching."""
import os
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from openai import OpenAI
from cache import lookup, store, get_stats
from dotenv import load_dotenv

load_dotenv()
app = FastAPI(title="Semantic Cache Proxy")
oa  = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

@app.post("/v1/chat/completions")
async def completions(request: Request):
    body   = await request.json()
    model  = body.get("model","gpt-4o-mini")
    msgs   = body.get("messages",[])
    ns     = request.headers.get("x-cache-namespace","default")
    prompt = " ".join(m["content"] for m in msgs if m["role"]=="user")

    cached, similarity = lookup(prompt, ns)
    if cached:
        return JSONResponse({
            "choices":[{"message":{"role":"assistant","content":cached},"finish_reason":"stop"}],
            "model": model, "x_cache": "HIT", "x_cache_similarity": round(similarity,4),
        }, headers={"x-cache":"HIT","x-cache-similarity":str(round(similarity,4))})

    # Cache miss — call real API
    resp   = oa.chat.completions.create(model=model, messages=msgs)
    text   = resp.choices[0].message.content
    store(prompt, text, model, ns)

    result = resp.model_dump()
    result["x_cache"] = "MISS"; result["x_cache_similarity"] = round(similarity,4)
    return JSONResponse(result, headers={"x-cache":"MISS","x-cache-similarity":str(round(similarity,4))})

@app.get("/v1/cache/stats")
def stats(): return get_stats()

@app.delete("/v1/cache")
def clear_cache(namespace: str = "default"):
    import sqlite3
    from pathlib import Path
    c = sqlite3.connect(Path(__file__).parent.parent/"cache.db")
    c.execute("DELETE FROM entries WHERE namespace=?", (namespace,)); c.commit(); c.close()
    return {"cleared": namespace}

if __name__ == "__main__":
    import uvicorn; uvicorn.run(app, host="0.0.0.0", port=8000)
