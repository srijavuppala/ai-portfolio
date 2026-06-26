"""Citation-aware answer generation.

Instructs GPT-4o-mini to include inline citations like [Doc 1], [Doc 2]
and validates that every citation reference in the text exists in the
retrieved document set.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


@dataclass
class CitedAnswer:
    """Result of citation-aware answer generation.

    Attributes
    ----------
    text:
        The generated answer with inline [Doc N] citations.
    citations:
        Maps each citation label (e.g. "[Doc 1]") to source metadata.
        Metadata includes ``source`` (filename/URL) and a ``snippet``
        (first 200 chars of the chunk used).
    is_valid:
        True when every citation referenced in ``text`` is present in
        ``citations`` and every citation in ``citations`` appears in
        ``text``. False indicates a hallucinated or missing citation.
    validation_warnings:
        Human-readable list of validation issues, empty when valid.
    """

    text: str
    citations: dict[str, dict]
    is_valid: bool
    validation_warnings: list[str]

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "citations": self.citations,
            "is_valid": self.is_valid,
            "validation_warnings": self.validation_warnings,
        }


# ---------------------------------------------------------------------------
# Core generation
# ---------------------------------------------------------------------------

_CITATION_SYSTEM = """\
You are a precise research assistant. Answer questions using ONLY the provided
documents. For every factual claim, include an inline citation like [Doc 1] or
[Doc 2] referring to the document numbers supplied in the context.

Rules:
- Never state a fact without a citation.
- You may cite the same document multiple times.
- If the documents do not contain enough information, say so explicitly and
  still cite whichever documents are partially relevant.
- Do NOT fabricate information not present in the documents.
"""


def generate_with_citations(
    question: str,
    docs: list[dict],
    *,
    model: str = "gpt-4o-mini",
) -> CitedAnswer:
    """Generate a citation-grounded answer for *question* using *docs*.

    Parameters
    ----------
    question:
        The user's question.
    docs:
        List of retrieved document dicts. Each must contain at minimum:
        ``{"id": str, "text": str, "source": str}``.
        Additional metadata fields (e.g. ``chunk_idx``, ``url``) are
        preserved in the returned citation map.
    model:
        OpenAI chat model to use.

    Returns
    -------
    CitedAnswer
        The generated text with inline citations plus a validated citation
        map.
    """
    if not docs:
        return CitedAnswer(
            text="No relevant documents were retrieved. Cannot generate a grounded answer.",
            citations={},
            is_valid=True,
            validation_warnings=["No documents provided."],
        )

    # Build numbered context block
    context_lines: list[str] = []
    doc_label_map: dict[str, dict] = {}  # "[Doc N]" → metadata
    for i, doc in enumerate(docs, start=1):
        label = f"[Doc {i}]"
        doc_label_map[label] = {
            "source": doc.get("source", "unknown"),
            "doc_id": doc.get("id", f"doc_{i}"),
            "snippet": doc.get("text", "")[:200],
            **{
                k: v
                for k, v in doc.items()
                if k not in ("text", "id", "source")
            },
        }
        context_lines.append(f"{label}\nSource: {doc.get('source', 'unknown')}\n{doc['text']}")

    context = "\n\n---\n\n".join(context_lines)

    user_prompt = (
        f"Documents:\n\n{context}\n\n"
        f"Question: {question}\n\n"
        f"Answer with inline citations [Doc N] for every claim:"
    )

    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": _CITATION_SYSTEM},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
    )
    answer_text = resp.choices[0].message.content.strip()

    # Validate citations
    cited_answer = _validate_citations(answer_text, doc_label_map)
    return cited_answer


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

_CITATION_RE = re.compile(r"\[Doc\s*\d+\]")


def _validate_citations(text: str, doc_label_map: dict[str, dict]) -> CitedAnswer:
    """Check that every citation in *text* exists in *doc_label_map*.

    Also normalises spacing variations like "[Doc  1]" → "[Doc 1]".
    """
    # Normalise whitespace inside brackets
    normalised_text = re.sub(r"\[Doc\s+(\d+)\]", r"[Doc \1]", text)

    referenced = set(_CITATION_RE.findall(normalised_text))
    available = set(doc_label_map.keys())

    warnings: list[str] = []

    # Citations in text that don't correspond to any provided doc
    hallucinated = referenced - available
    for label in sorted(hallucinated):
        warnings.append(
            f"Citation {label} appears in the answer but was not in the retrieved documents."
        )

    # Docs provided but never cited (informational, not an error)
    uncited = available - referenced
    for label in sorted(uncited):
        warnings.append(
            f"Document {label} was retrieved but not cited in the answer."
        )

    # Build the citation map with only labels that were actually referenced
    citations: dict[str, dict] = {
        label: doc_label_map[label]
        for label in referenced
        if label in doc_label_map
    }

    is_valid = len(hallucinated) == 0

    return CitedAnswer(
        text=normalised_text,
        citations=citations,
        is_valid=is_valid,
        validation_warnings=warnings,
    )


# ---------------------------------------------------------------------------
# Convenience: generate from question string, fetching docs automatically
# ---------------------------------------------------------------------------

def answer_with_citations(question: str, top_k: int = 4) -> CitedAnswer:
    """End-to-end: retrieve docs then generate a cited answer."""
    from retriever import retrieve  # noqa: PLC0415

    docs = retrieve(question, top_k)
    return generate_with_citations(question, docs)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    q = "How do I configure the embedding model?"
    print(f"Question: {q}\n")
    result = answer_with_citations(q)
    print("Answer:\n", result.text)
    print("\nCitations:")
    for label, meta in result.citations.items():
        print(f"  {label} → {meta['source']}  (snippet: {meta['snippet'][:80]}…)")
    print("\nValid:", result.is_valid)
    if result.validation_warnings:
        print("Warnings:")
        for w in result.validation_warnings:
            print(" -", w)
