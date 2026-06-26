"""FastAPI agent orchestration service."""
import sqlite3, json
from pathlib import Path
from fastapi import FastAPI, BackgroundTasks
from pydantic import BaseModel
from supervisor import run_task

app = FastAPI(title="Agent Orchestration System")
DB  = Path(__file__).parent.parent / "tasks.db"

class TaskReq(BaseModel):
    goal: str

@app.post("/tasks")
def create_task(req: TaskReq, background_tasks: BackgroundTasks):
    # For demo, run synchronously; in prod use background + polling
    import threading, uuid
    task_id = str(uuid.uuid4())[:8]
    
    def _run():
        try: run_task(req.goal)
        except Exception as e: print(f"Task error: {e}")
    
    t = threading.Thread(target=_run, daemon=True); t.start()
    return {"task_id": "running", "message": "Task started. Poll /tasks for results.", "goal": req.goal}

@app.post("/tasks/sync")
def run_sync(req: TaskReq):
    """Run synchronously (blocking) — good for demos."""
    return run_task(req.goal)

@app.get("/tasks")
def list_tasks():
    if not DB.exists(): return []
    c = sqlite3.connect(DB)
    rows = c.execute("SELECT id, goal, status, created_at FROM tasks ORDER BY rowid DESC LIMIT 20").fetchall()
    c.close()
    return [{"id":r[0],"goal":r[1],"status":r[2],"created_at":r[3]} for r in rows]

@app.get("/tasks/{task_id}")
def get_task(task_id: str):
    if not DB.exists(): return {"error": "no tasks yet"}
    c = sqlite3.connect(DB)
    task = c.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    subtasks = c.execute("SELECT * FROM subtasks WHERE task_id=?", (task_id,)).fetchall()
    c.close()
    if not task: return {"error": "not found"}
    cols_t = ["id","goal","status","created_at","completed_at","result"]
    cols_s = ["id","task_id","description","specialist","depends_on","status","output","started_at","completed_at"]
    return {**dict(zip(cols_t, task)), "subtasks": [dict(zip(cols_s, s)) for s in subtasks]}

@app.get("/health")
def health(): return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn; uvicorn.run(app, host="0.0.0.0", port=8000)
