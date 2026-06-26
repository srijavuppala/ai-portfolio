"""Detect stale documentation after code changes."""
import os, json
from openai import OpenAI
from pathlib import Path
from parser import parse_python_file, parse_markdown_file
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def get_git_diff(repo_path: str = ".") -> str:
    import subprocess
    result = subprocess.run(["git","diff","HEAD~1","HEAD","--","*.py"], capture_output=True, text=True, cwd=repo_path)
    return result.stdout

def check_staleness(doc_section, new_code: str) -> dict:
    prompt = f"""Does this documentation accurately describe the new code?

Documentation ({doc_section.heading}):
{doc_section.content}

New code:
{new_code}

Return JSON: {{"is_stale": bool, "reason": "...", "suggested_fix": "..."}}"""

    r = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"user","content":prompt}],
        response_format={"type":"json_object"},
    )
    return json.loads(r.choices[0].message.content)

def scan_repo(code_dir: str, docs_dir: str) -> list[dict]:
    """Scan for stale doc sections."""
    code_chunks = []
    for f in Path(code_dir).rglob("*.py"):
        code_chunks.extend(parse_python_file(str(f)))

    doc_sections = []
    for f in Path(docs_dir).rglob("*.md"):
        doc_sections.extend(parse_markdown_file(str(f)))

    stale = []
    for section in doc_sections:
        # Find matching code chunks by name reference
        for ref in section.code_refs:
            matching = [c for c in code_chunks if c.name == ref]
            if matching:
                result = check_staleness(section, matching[0].body)
                if result.get("is_stale"):
                    stale.append({
                        "doc_file": section.file, "section": section.heading,
                        "code_ref": ref, "reason": result["reason"],
                        "suggested_fix": result["suggested_fix"],
                        "confidence": "high" if len(section.code_refs) == 1 else "medium"
                    })
    return stale

if __name__ == "__main__":
    stale = scan_repo("sample_code", "sample_docs")
    for item in stale:
        print(f"\n🔴 Stale: [{item['doc_file']}] {item['section']}")
        print(f"   Reason: {item['reason']}")
        print(f"   Fix: {item['suggested_fix']}")
    if not stale:
        print("✅ All documentation appears up to date!")
