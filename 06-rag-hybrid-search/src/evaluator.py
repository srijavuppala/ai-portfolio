"""RAGAS-style RAG evaluation using GPT-4o-mini as judge.

Metrics
-------
- context_precision   : Was the retrieved context actually relevant to the question?
- answer_faithfulness : Did the answer stick to what the context says?
- answer_relevancy    : Did the answer actually address the question asked?

Each metric is scored 0–1. Results are persisted to SQLite.
"""
from __future__ import annotations

import json
import os
import sqlite3
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
DB_PATH = Path(__file__).parent.parent / "eval_results.db"


# ---------------------------------------------------------------------------
# DB setup
# ---------------------------------------------------------------------------

def _init_db() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS eval_runs (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            run_ts   TEXT    DEFAULT (datetime('now')),
            model    TEXT,
            n_questions INTEGER,
            avg_context_precision   REAL,
            avg_answer_faithfulness REAL,
            avg_answer_relevancy    REAL,
            avg_overall             REAL
        );

        CREATE TABLE IF NOT EXISTS eval_results (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id      INTEGER REFERENCES eval_runs(id),
            question    TEXT,
            ground_truth TEXT,
            generated_answer TEXT,
            context_used TEXT,
            context_precision   REAL,
            answer_faithfulness REAL,
            answer_relevancy    REAL,
            overall_score       REAL,
            judge_reasoning     TEXT,
            eval_ts  TEXT DEFAULT (datetime('now'))
        );
    """)
    conn.commit()
    conn.close()


_init_db()


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------

@dataclass
class QuestionResult:
    question: str
    ground_truth: str
    generated_answer: str
    context_used: str
    context_precision: float
    answer_faithfulness: float
    answer_relevancy: float
    overall_score: float
    judge_reasoning: str


@dataclass
class EvalSummary:
    n_questions: int
    avg_context_precision: float
    avg_answer_faithfulness: float
    avg_answer_relevancy: float
    avg_overall: float
    per_question: list[dict[str, Any]]
    run_id: int


# ---------------------------------------------------------------------------
# Judge prompt helpers
# ---------------------------------------------------------------------------

_JUDGE_SYSTEM = (
    "You are an expert RAG evaluation judge. Score the provided dimension "
    "strictly from 0.0 to 1.0 based on the rubric. Return ONLY valid JSON."
)


def _judge(prompt: str) -> dict:
    """Call GPT-4o-mini as judge and parse JSON response."""
    for attempt in range(3):
        try:
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": _JUDGE_SYSTEM},
                    {"role": "user", "content": prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0,
            )
            return json.loads(resp.choices[0].message.content)
        except Exception as exc:
            if attempt == 2:
                raise
            time.sleep(1.5 * (attempt + 1))
    return {}


def _score_context_precision(question: str, context: str) -> tuple[float, str]:
    """Is the retrieved context relevant to the question?"""
    prompt = f"""Rate how relevant the retrieved context is for answering the question.

Question: {question}

Retrieved Context:
{context}

Rubric:
- 1.0: Every sentence in the context is directly relevant to answering the question.
- 0.7: Most context is relevant; minor irrelevant passages present.
- 0.4: Some relevant information but significant noise or off-topic content.
- 0.0: Context is completely unrelated to the question.

Return JSON: {{"score": <0.0–1.0>, "reasoning": "<one sentence>"}}"""
    result = _judge(prompt)
    return float(result.get("score", 0.0)), result.get("reasoning", "")


def _score_answer_faithfulness(answer: str, context: str) -> tuple[float, str]:
    """Did the answer stay grounded in the context (no hallucination)?"""
    prompt = f"""Rate how faithfully the generated answer is grounded in the provided context.

Context:
{context}

Generated Answer:
{answer}

Rubric:
- 1.0: Every claim in the answer is directly supported by the context.
- 0.7: Most claims are supported; one minor inference not explicitly stated.
- 0.4: Some claims are supported but several additions or hallucinations.
- 0.0: Answer contradicts or ignores the context entirely.

Return JSON: {{"score": <0.0–1.0>, "reasoning": "<one sentence>"}}"""
    result = _judge(prompt)
    return float(result.get("score", 0.0)), result.get("reasoning", "")


def _score_answer_relevancy(question: str, answer: str) -> tuple[float, str]:
    """Did the answer actually address the question?"""
    prompt = f"""Rate how well the generated answer addresses the original question.

Question: {question}

Generated Answer:
{answer}

Rubric:
- 1.0: Answer directly and completely addresses what was asked.
- 0.7: Answer addresses the question but is vague or partially complete.
- 0.4: Answer touches the topic but misses the core of what was asked.
- 0.0: Answer is off-topic or refuses to answer without good reason.

Return JSON: {{"score": <0.0–1.0>, "reasoning": "<one sentence>"}}"""
    result = _judge(prompt)
    return float(result.get("score", 0.0)), result.get("reasoning", "")


# ---------------------------------------------------------------------------
# Main evaluation entry point
# ---------------------------------------------------------------------------

def evaluate_retrieval(
    questions: list[str],
    ground_truth_answers: list[str],
    *,
    top_k: int = 4,
    model: str = "gpt-4o-mini",
) -> EvalSummary:
    """Run RAGAS-style evaluation over a list of questions.

    Parameters
    ----------
    questions:
        Natural-language questions to evaluate.
    ground_truth_answers:
        Reference answers corresponding to each question (used for context
        only — the judge compares against generated output, not these).
    top_k:
        Number of chunks to retrieve per question.
    model:
        OpenAI model used for answer generation (not the judge).

    Returns
    -------
    EvalSummary with per-question breakdown and aggregate metrics.
    """
    if len(questions) != len(ground_truth_answers):
        raise ValueError("questions and ground_truth_answers must have the same length")

    # Import here to avoid circular deps when this module is imported standalone
    from retriever import retrieve  # noqa: PLC0415

    per_question: list[QuestionResult] = []

    for question, ground_truth in zip(questions, ground_truth_answers):
        # Step 1: retrieve context
        chunks = retrieve(question, top_k)
        context_parts = [
            f"[Doc {i + 1}: {c['source']}]\n{c['text']}"
            for i, c in enumerate(chunks)
        ]
        context = "\n\n".join(context_parts) if context_parts else "(no context retrieved)"

        # Step 2: generate answer using retrieved context
        gen_prompt = (
            f"Answer using ONLY the context below. "
            f"If the answer is not in the context, say so.\n\n"
            f"Context:\n{context}\n\nQuestion: {question}"
        )
        gen_resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": gen_prompt}],
            temperature=0,
        )
        generated_answer = gen_resp.choices[0].message.content.strip()

        # Step 3: score each dimension
        cp_score, cp_reason = _score_context_precision(question, context)
        af_score, af_reason = _score_answer_faithfulness(generated_answer, context)
        ar_score, ar_reason = _score_answer_relevancy(question, generated_answer)
        overall = round((cp_score + af_score + ar_score) / 3, 4)

        combined_reasoning = (
            f"Context precision: {cp_reason} | "
            f"Faithfulness: {af_reason} | "
            f"Relevancy: {ar_reason}"
        )

        per_question.append(
            QuestionResult(
                question=question,
                ground_truth=ground_truth,
                generated_answer=generated_answer,
                context_used=context,
                context_precision=round(cp_score, 4),
                answer_faithfulness=round(af_score, 4),
                answer_relevancy=round(ar_score, 4),
                overall_score=overall,
                judge_reasoning=combined_reasoning,
            )
        )

    # Aggregate metrics
    n = len(per_question)
    avg_cp = round(sum(r.context_precision for r in per_question) / n, 4)
    avg_af = round(sum(r.answer_faithfulness for r in per_question) / n, 4)
    avg_ar = round(sum(r.answer_relevancy for r in per_question) / n, 4)
    avg_overall = round((avg_cp + avg_af + avg_ar) / 3, 4)

    # Persist to SQLite
    conn = sqlite3.connect(DB_PATH)
    cur = conn.execute(
        """INSERT INTO eval_runs
           (model, n_questions, avg_context_precision, avg_answer_faithfulness,
            avg_answer_relevancy, avg_overall)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (model, n, avg_cp, avg_af, avg_ar, avg_overall),
    )
    run_id = cur.lastrowid
    for r in per_question:
        conn.execute(
            """INSERT INTO eval_results
               (run_id, question, ground_truth, generated_answer, context_used,
                context_precision, answer_faithfulness, answer_relevancy,
                overall_score, judge_reasoning)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                run_id, r.question, r.ground_truth, r.generated_answer,
                r.context_used, r.context_precision, r.answer_faithfulness,
                r.answer_relevancy, r.overall_score, r.judge_reasoning,
            ),
        )
    conn.commit()
    conn.close()

    summary = EvalSummary(
        n_questions=n,
        avg_context_precision=avg_cp,
        avg_answer_faithfulness=avg_af,
        avg_answer_relevancy=avg_ar,
        avg_overall=avg_overall,
        per_question=[asdict(r) for r in per_question],
        run_id=run_id,
    )
    return summary


def load_eval_history() -> list[dict]:
    """Return all past eval runs from SQLite."""
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT * FROM eval_runs ORDER BY run_ts DESC"
    ).fetchall()
    cols = [d[0] for d in conn.execute("SELECT * FROM eval_runs LIMIT 0").description or []]
    conn.close()
    # Fallback column names if table is empty
    col_names = ["id", "run_ts", "model", "n_questions",
                 "avg_context_precision", "avg_answer_faithfulness",
                 "avg_answer_relevancy", "avg_overall"]
    return [dict(zip(col_names, row)) for row in rows]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    sample_questions = [
        "What is the main purpose of this library?",
        "How do I install the package?",
        "What configuration options are available?",
    ]
    sample_answers = [
        "It provides hybrid semantic search over documents.",
        "Use pip install to install it.",
        "You can configure chunk size, overlap, and similarity threshold.",
    ]

    print("Running RAGAS-style evaluation …")
    summary = evaluate_retrieval(sample_questions, sample_answers)
    print(f"\nRun ID: {summary.run_id}")
    print(f"Questions evaluated: {summary.n_questions}")
    print(f"Context Precision:   {summary.avg_context_precision:.2%}")
    print(f"Answer Faithfulness: {summary.avg_answer_faithfulness:.2%}")
    print(f"Answer Relevancy:    {summary.avg_answer_relevancy:.2%}")
    print(f"Overall:             {summary.avg_overall:.2%}")
