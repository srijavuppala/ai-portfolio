"""Specialist agents: Research, Code, Write."""
import os, json
from openai import OpenAI
from tools import web_search, execute_code, write_document
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def research_agent(task_desc: str, context: dict) -> str:
    """Searches for information and synthesizes findings."""
    # Determine what to search for
    plan_r = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"user","content":f"What specific search queries would best answer this task? List 2-3 queries, one per line.\nTask: {task_desc}\nContext: {json.dumps(context)[:500]}"}]
    )
    queries = [q.strip() for q in plan_r.choices[0].message.content.strip().split("\n") if q.strip()][:3]
    
    results = []
    for q in queries:
        results.append(f"[Search: {q}]\n{web_search(q)}")
    
    # Synthesize
    synth = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role":"system","content":"You are a research analyst. Synthesize search results into a comprehensive, factual summary."},
                  {"role":"user","content":f"Task: {task_desc}\n\nSearch Results:\n{'='*40}\n".join(results[:2])}]
    )
    return synth.choices[0].message.content

def code_agent(task_desc: str, context: dict) -> str:
    """Writes and executes Python code."""
    code_r = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role":"system","content":"Write clean, executable Python code. Output ONLY the code, no markdown."},
                  {"role":"user","content":f"Write Python code to: {task_desc}\nContext: {json.dumps(context)[:500]}"}]
    )
    code = code_r.choices[0].message.content.strip().strip("```python").strip("```").strip()
    result = execute_code(code)
    output = result.get("output","") or result.get("error","")
    return f"```python\n{code}\n```\n\nOutput:\n{output}"

def write_agent(task_desc: str, context: dict) -> str:
    """Drafts documents and written content."""
    return write_document(f"Task: {task_desc}\nContext summary: {json.dumps(context)[:1000]}")

SPECIALIST_FNS = {
    "research": research_agent,
    "code": code_agent,
    "write": write_agent,
    "data": research_agent,  # simplified: data agent uses research for now
}
