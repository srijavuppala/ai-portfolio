"""Tool registry for specialist agents."""
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def web_search(query: str) -> str:
    """Simulate web search (swap for Tavily/Serper in production)."""
    r = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"system","content":"You are a search engine. Answer the query with factual information as if you searched the web. Include specific details, numbers, and dates where relevant."},
                  {"role":"user","content":f"Search query: {query}"}]
    )
    return r.choices[0].message.content

def execute_code(code: str, language: str = "python") -> dict:
    """Execute code safely (uses exec in a restricted namespace for demo)."""
    if language != "python":
        return {"error": f"Only Python supported in demo mode", "output": ""}
    namespace = {}
    captured = []
    import io, sys
    old_stdout = sys.stdout
    sys.stdout = io.StringIO()
    try:
        exec(code, {"__builtins__": {"print": print, "range": range, "len": len, "sum": sum,
                                      "max": max, "min": min, "sorted": sorted, "list": list,
                                      "dict": dict, "str": str, "int": int, "float": float}})
        output = sys.stdout.getvalue()
        return {"output": output, "error": None, "success": True}
    except Exception as e:
        return {"output": "", "error": str(e), "success": False}
    finally:
        sys.stdout = old_stdout

def write_document(outline: str, style: str = "professional") -> str:
    """Generate a document from an outline."""
    r = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role":"system","content":f"Write a {style} document based on this outline. Be comprehensive and well-structured."},
                  {"role":"user","content":outline}]
    )
    return r.choices[0].message.content

TOOL_REGISTRY = {
    "web_search": {"fn": web_search, "description": "Search for information on the web"},
    "execute_code": {"fn": execute_code, "description": "Execute Python code and return output"},
    "write_document": {"fn": write_document, "description": "Write a structured document from an outline"},
}
