"""Parse codebase functions and doc sections."""
import ast, re
from pathlib import Path
from dataclasses import dataclass

@dataclass
class CodeChunk:
    file: str; name: str; signature: str; docstring: str; body: str

@dataclass
class DocSection:
    file: str; heading: str; content: str; code_refs: list[str]

def parse_python_file(path: str) -> list[CodeChunk]:
    chunks = []
    try:
        tree = ast.parse(Path(path).read_text())
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                sig = f"def {node.name}(" if isinstance(node, (ast.FunctionDef,ast.AsyncFunctionDef)) else f"class {node.name}"
                doc = ast.get_docstring(node) or ""
                chunks.append(CodeChunk(file=path, name=node.name, signature=sig, docstring=doc, body=ast.unparse(node)[:500]))
    except: pass
    return chunks

def parse_markdown_file(path: str) -> list[DocSection]:
    content = Path(path).read_text()
    sections = []; current_h = ""; current_content = []
    for line in content.splitlines():
        if line.startswith("#"):
            if current_h:
                text = "\n".join(current_content)
                refs = re.findall(r'`([a-zA-Z_][a-zA-Z0-9_]*)`', text)
                sections.append(DocSection(path, current_h, text, refs))
            current_h = line.lstrip("#").strip(); current_content = []
        else:
            current_content.append(line)
    if current_h:
        text = "\n".join(current_content)
        refs = re.findall(r'`([a-zA-Z_][a-zA-Z0-9_]*)`', text)
        sections.append(DocSection(path, current_h, text, refs))
    return sections
