"""
Core doc staleness checker using embedding similarity.

Usage:
    from doc_checker import check_file_staleness
    result = check_file_staleness("src/api.py", "docs/api_reference.md")
    print(result.is_stale, result.similarity_score)
"""
import os
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
STALENESS_THRESHOLD = float(os.getenv("STALENESS_THRESHOLD", "0.75"))
EMBED_MODEL = "text-embedding-3-small"


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class StalenessResult:
    file: str
    doc_path: str
    similarity_score: float
    is_stale: bool
    suggested_update: Optional[str] = None
    stale_reason: Optional[str] = None


# ---------------------------------------------------------------------------
# Embedding helpers
# ---------------------------------------------------------------------------

def _embed(text: str) -> list[float]:
    """Return the embedding vector for a text string."""
    resp = client.embeddings.create(
        model=EMBED_MODEL,
        input=text[:8000],   # stay well within token limit
    )
    return resp.data[0].embedding


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    dot = sum(x * y for x, y in zip(a, b))
    mag_a = sum(x * x for x in a) ** 0.5
    mag_b = sum(x * x for x in b) ** 0.5
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


# ---------------------------------------------------------------------------
# Suggested-update generator
# ---------------------------------------------------------------------------

def _generate_update(code_text: str, doc_text: str, reason: str) -> str:
    """Ask GPT-4o to rewrite the stale doc section."""
    prompt = f"""You are a technical writer. The following documentation is stale relative to the code.

Current documentation:
{doc_text[:3000]}

Current code:
{code_text[:3000]}

Why it is stale: {reason}

Rewrite the documentation to accurately describe the current code.
Preserve the original Markdown structure, headings, and tone.
Return ONLY the corrected documentation text."""

    r = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )
    return r.choices[0].message.content.strip()


def _explain_staleness(code_text: str, doc_text: str) -> str:
    """Ask GPT-4o-mini for a brief explanation of why the docs are stale."""
    prompt = f"""In one sentence, explain the most important way this documentation
is out of date relative to the code.

Documentation (excerpt):
{doc_text[:1500]}

Code (excerpt):
{code_text[:1500]}

Return only the one-sentence explanation."""
    r = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
    )
    return r.choices[0].message.content.strip()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def check_file_staleness(
    code_path: str,
    doc_path: str,
    generate_fix: bool = True,
) -> StalenessResult:
    """
    Compare a source code file against its documentation using embedding similarity.

    Parameters
    ----------
    code_path   : Path to the Python (or other) source file.
    doc_path    : Path to the Markdown documentation file.
    generate_fix: If True and the doc is stale, call GPT-4o to suggest an update.

    Returns
    -------
    StalenessResult with similarity_score, is_stale flag, and optional suggested_update.
    """
    code_text = Path(code_path).read_text(encoding="utf-8")
    doc_text  = Path(doc_path).read_text(encoding="utf-8")

    code_vec = _embed(code_text)
    doc_vec  = _embed(doc_text)
    score    = round(_cosine_similarity(code_vec, doc_vec), 4)
    is_stale = score < STALENESS_THRESHOLD

    suggested_update: Optional[str] = None
    stale_reason: Optional[str] = None

    if is_stale and generate_fix:
        stale_reason     = _explain_staleness(code_text, doc_text)
        suggested_update = _generate_update(code_text, doc_text, stale_reason)

    return StalenessResult(
        file=code_path,
        doc_path=doc_path,
        similarity_score=score,
        is_stale=is_stale,
        suggested_update=suggested_update,
        stale_reason=stale_reason,
    )


def check_directory(
    code_dir: str,
    docs_dir: str,
    generate_fix: bool = True,
) -> list[StalenessResult]:
    """
    Scan an entire directory pair and return staleness results for every
    code/doc pair where a matching filename can be inferred.

    Matching heuristic: `api.py` ↔ `api_reference.md` or `api.md`.
    """
    code_files = list(Path(code_dir).rglob("*.py"))
    doc_files  = list(Path(docs_dir).rglob("*.md"))

    results: list[StalenessResult] = []
    for code_file in code_files:
        stem = code_file.stem  # e.g. "api"
        # find a doc whose stem starts with the code stem
        matched = [d for d in doc_files if d.stem.startswith(stem)]
        for doc_file in matched:
            result = check_file_staleness(
                str(code_file), str(doc_file), generate_fix=generate_fix
            )
            results.append(result)

    return results
