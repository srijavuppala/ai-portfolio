"""Auto-repair stale documentation sections."""
import os, json
from openai import OpenAI
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def repair_section(original_content: str, new_code: str, staleness_reason: str) -> str:
    prompt = f"""Rewrite ONLY the stale parts of this documentation. Keep accurate parts unchanged.
Preserve the original writing style, tone, and structure.

Current documentation:
{original_content}

New code:
{new_code}

What's stale: {staleness_reason}

Return only the corrected documentation text (no JSON wrapper)."""
    r = client.chat.completions.create(
        model="gpt-4o", messages=[{"role":"user","content":prompt}]
    )
    return r.choices[0].message.content

def apply_fix(stale_item: dict, code_dir: str = "sample_code", docs_dir: str = "sample_docs"):
    from parser import parse_python_file, parse_markdown_file
    # Get new code
    for f in Path(code_dir).rglob("*.py"):
        chunks = parse_python_file(str(f))
        for c in chunks:
            if c.name == stale_item["code_ref"]:
                # Read doc file and fix the section
                doc_path = Path(stale_item["doc_file"])
                content = doc_path.read_text()
                fixed = repair_section(stale_item.get("original_content",""), c.body, stale_item["reason"])
                # Simple replacement: find heading and replace content until next heading
                import re
                pattern = rf"(## {re.escape(stale_item['section'])}\n)(.*?)(?=\n## |\Z)"
                new_content = re.sub(pattern, f"## {stale_item['section']}\n{fixed}\n", content, flags=re.DOTALL)
                doc_path.write_text(new_content)
                print(f"✅ Fixed [{stale_item['doc_file']}] section: {stale_item['section']}")
                return fixed
    return None
