"""FastAPI prompt versioning + A/B service."""
import os, json
from fastapi import FastAPI, Header
from pydantic import BaseModel
from openai import OpenAI
from store import register_version, set_active, get_active, list_versions
from experiment import create_experiment, assign_variant, record_observation, get_results
import time
from dotenv import load_dotenv

load_dotenv()
app = FastAPI(title="Prompt A/B Testing Platform")
oa  = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

class VersionReq(BaseModel):
    name: str; version: str; template: str; description: str = ""
class ExperimentReq(BaseModel):
    name: str; variants: list[str]; weights: list[float] = None; min_samples: int = 30
class RunReq(BaseModel):
    prompt_name: str; variables: dict = {}; experiment_id: str = None; user_id: str = "anonymous"

@app.post("/versions")
def create_version(req: VersionReq):
    vid = register_version(req.name, req.version, req.template, req.description)
    return {"id": vid, "message": "Version registered"}

@app.post("/versions/{name}/activate")
def activate(name: str, version: str):
    set_active(name, version); return {"activated": version}

@app.get("/versions/{name}")
def versions(name: str): return list_versions(name)

@app.post("/experiments")
def new_experiment(req: ExperimentReq):
    eid = create_experiment(req.name, req.variants, req.weights, min_samples=req.min_samples)
    return {"experiment_id": eid}

@app.get("/experiments/{eid}")
def experiment_results(eid: str): return get_results(eid)

@app.post("/run")
def run(req: RunReq):
    # Pick variant
    variant = None
    if req.experiment_id:
        variant = assign_variant(req.experiment_id, req.user_id)
    prompt_version = get_active(req.prompt_name) if not variant else \
                     next((v for v in list_versions(req.prompt_name) if v["version"]==variant), get_active(req.prompt_name))
    if not prompt_version: return {"error": f"No active version for {req.prompt_name}"}
    
    template = prompt_version["template"]
    for k, v in req.variables.items():
        template = template.replace(f"{{{{{k}}}}}", str(v))
    
    t0 = time.perf_counter()
    r  = oa.chat.completions.create(model="gpt-4o-mini", messages=[{"role":"user","content":template}])
    ms = (time.perf_counter()-t0)*1000
    output = r.choices[0].message.content
    
    if req.experiment_id and variant:
        # Auto-score with LLM judge
        judge = oa.chat.completions.create(model="gpt-4o-mini",
            messages=[{"role":"user","content":f"Rate this response quality 1-5 (return only the number):\n{output}"}])
        try: score = float(judge.choices[0].message.content.strip()[0]) / 5
        except: score = 0.6
        record_observation(req.experiment_id, variant, score, ms)
    
    return {"output": output, "variant": variant or prompt_version["version"], "latency_ms": round(ms,1)}

if __name__ == "__main__":
    import uvicorn; uvicorn.run(app, host="0.0.0.0", port=8000)
