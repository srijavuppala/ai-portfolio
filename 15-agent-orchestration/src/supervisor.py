"""Supervisor agent: decomposes tasks, orchestrates specialists, manages memory."""
import os, json, time, uuid, sqlite3
from pathlib import Path
from openai import OpenAI
from pydantic import BaseModel
from memory import working_set, working_get, working_clear, save_episode, recall_episodes
from agents import SPECIALIST_FNS
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
DB = Path(__file__).parent.parent / "tasks.db"

def init_tasks_db():
    c = sqlite3.connect(DB)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS tasks(
        id TEXT PRIMARY KEY, goal TEXT, status TEXT,
        created_at TEXT, completed_at TEXT, result TEXT);
    CREATE TABLE IF NOT EXISTS subtasks(
        id TEXT, task_id TEXT, description TEXT, specialist TEXT,
        depends_on TEXT, status TEXT, output TEXT, started_at TEXT, completed_at TEXT);
    """)
    c.commit(); c.close()
init_tasks_db()

class SubTask(BaseModel):
    id: str; description: str; specialist: str; depends_on: list[str] = []

def decompose(goal: str, context: list[dict] = []) -> list[SubTask]:
    context_str = "\n".join([f"- [{e['ts']}] {e['goal']}: {e['outcome'][:100]}" for e in context])
    r = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role":"system","content":"""Break complex goals into ordered subtasks.
Specialists: research (web search/info gathering), code (write/run Python), write (drafting/documents), data (analysis).
Keep it to 3-5 subtasks max. Return JSON array: [{"id":"t1","description":"...","specialist":"research","depends_on":[]}]"""},
            {"role":"user","content":f"Goal: {goal}\n\nPast episodes:\n{context_str or 'None'}"}
        ],
        response_format={"type":"json_object"},
    )
    data = json.loads(r.choices[0].message.content)
    subtasks_raw = data if isinstance(data, list) else data.get("subtasks", data.get("tasks", []))
    return [SubTask(**s) for s in subtasks_raw]

def run_task(goal: str) -> dict:
    task_id = str(uuid.uuid4())[:8]
    t_start = time.time()
    
    # Recall relevant episodes
    episodes = recall_episodes(goal)
    
    # Decompose
    print(f"\n🎯 Task {task_id}: {goal}")
    subtasks = decompose(goal, episodes)
    print(f"📋 Plan: {len(subtasks)} subtasks")
    
    # Store in DB
    c = sqlite3.connect(DB)
    c.execute("INSERT INTO tasks VALUES(?,?,?,datetime('now'),NULL,NULL)", (task_id, goal, "running"))
    for st in subtasks:
        c.execute("INSERT INTO subtasks VALUES(?,?,?,?,?,?,NULL,NULL,NULL)",
                  (st.id, task_id, st.description, st.specialist, json.dumps(st.depends_on), "pending"))
    c.commit(); c.close()
    
    # Execute in dependency order
    results = {}
    completed = set()
    working_set(task_id, "goal", goal)
    
    while len(completed) < len(subtasks):
        progress = False
        for st in subtasks:
            if st.id in completed: continue
            if not all(d in completed for d in st.depends_on): continue
            
            context = {dep: results[dep][:500] for dep in st.depends_on if dep in results}
            specialist_fn = SPECIALIST_FNS.get(st.specialist, SPECIALIST_FNS["research"])
            
            print(f"  [{st.specialist.upper()}] {st.description[:60]}...")
            c = sqlite3.connect(DB)
            c.execute("UPDATE subtasks SET status='running', started_at=datetime('now') WHERE id=? AND task_id=?", (st.id, task_id))
            c.commit(); c.close()
            
            output = specialist_fn(st.description, context)
            results[st.id] = output
            completed.add(st.id)
            working_set(task_id, f"result_{st.id}", output[:500])
            progress = True
            
            c = sqlite3.connect(DB)
            c.execute("UPDATE subtasks SET status='done', output=?, completed_at=datetime('now') WHERE id=? AND task_id=?",
                      (output[:2000], st.id, task_id))
            c.commit(); c.close()
        
        if not progress: break  # stuck on dependency cycle
    
    # Final synthesis
    final = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role":"system","content":"Synthesize the outputs from all completed subtasks into a cohesive final deliverable."},
                  {"role":"user","content":f"Goal: {goal}\n\nCompleted work:\n" + "\n\n".join([f"[{k}]: {v[:800]}" for k,v in results.items()])}]
    ).choices[0].message.content
    
    duration = time.time() - t_start
    save_episode(task_id, goal, [st.description for st in subtasks], final[:500], duration)
    working_clear(task_id)
    
    c = sqlite3.connect(DB)
    c.execute("UPDATE tasks SET status='done', completed_at=datetime('now'), result=? WHERE id=?", (final, task_id))
    c.commit(); c.close()
    
    return {"task_id": task_id, "goal": goal, "subtask_results": results, "final_output": final, "duration_s": round(duration,1)}

if __name__ == "__main__":
    result = run_task("Research the top 3 LLM providers and write a brief comparison of their pricing")
    print(f"\n{'='*60}\nFINAL OUTPUT:\n{result['final_output']}")
