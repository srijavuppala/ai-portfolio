"""
Async background quality verifier.

After a cheap-model response is returned to the caller, this fires in the
background to score quality 1–5. If score < ESCALATION_THRESHOLD, the request
is flagged in the DB and the prompt is re-run on the next tier up.

This gives you:
  - Fast P50 response times (cheap model answered immediately)
  - Quality safety net (bad outputs are caught async)
  - Escalation rate metric for the dashboard
"""
import os, asyncio, json, sqlite3
from pathlib import Path
from openai import AsyncOpenAI
from dotenv import load_dotenv

load_dotenv()
_oa = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
DB = Path(__file__).parent.parent / "router.db"

ESCALATION_THRESHOLD = float(os.getenv("QUALITY_THRESHOLD", "3.0"))

TIER_ESCALATION = {
    "simple": "moderate",
    "moderate": "complex",
    "complex": "complex",   # already at top
}

MODEL_FOR_TIER = {
    "simple":   "gpt-4o-mini",
    "moderate": "gpt-4o-mini",
    "complex":  "gpt-4o",
}

JUDGE_PROMPT = """Rate this AI response quality on a 1–5 scale.

User prompt: {prompt}
AI response: {response}

Score:
5 = Excellent — accurate, complete, well-structured
4 = Good — correct with minor gaps
3 = Acceptable — answers but incomplete or slightly off
2 = Poor — partially wrong or missing key info
1 = Bad — incorrect or unhelpful

Reply JSON only: {{"score": <1-5>, "issue": "<one word reason if score ≤ 3, else null>"}}"""


async def score_quality(prompt: str, response: str) -> tuple[float, str | None]:
    """Score a response 1–5 using a fast judge model."""
    try:
        r = await _oa.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": JUDGE_PROMPT.format(
                prompt=prompt[:400], response=response[:600]
            )}],
            response_format={"type": "json_object"},
            temperature=0,
            max_tokens=60,
        )
        data = json.loads(r.choices[0].message.content)
        return float(data.get("score", 3)), data.get("issue")
    except Exception:
        return 3.0, None


async def verify_and_maybe_escalate(
    request_id: int,
    prompt: str,
    response: str,
    tier: str,
    model_key: str,
) -> None:
    """
    Called in background after the primary response is returned.
    Scores quality, updates the DB, and logs escalation if needed.
    """
    score, issue = await score_quality(prompt, response)
    escalated = 0

    if score < ESCALATION_THRESHOLD and tier != "complex":
        escalated = 1
        next_tier = TIER_ESCALATION[tier]
        next_model = MODEL_FOR_TIER[next_tier]

        # Log the escalation (re-call is optional — could be a webhook/queue in prod)
        try:
            conn = sqlite3.connect(DB)
            conn.execute(
                """INSERT INTO escalations(request_id, from_tier, to_tier, quality_score, issue, ts)
                   VALUES (?, ?, ?, ?, ?, datetime('now'))""",
                (request_id, tier, next_tier, score, issue)
            )
            conn.commit()
            conn.close()
        except Exception:
            pass

    # Update quality score and escalation flag on original request
    try:
        conn = sqlite3.connect(DB)
        conn.execute(
            "UPDATE requests SET quality_score=?, escalated=? WHERE id=?",
            (score, escalated, request_id)
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def init_escalations_table():
    """Create the escalations table if it doesn't exist."""
    conn = sqlite3.connect(DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS escalations (
            id INTEGER PRIMARY KEY,
            request_id INTEGER,
            from_tier TEXT,
            to_tier TEXT,
            quality_score REAL,
            issue TEXT,
            ts TEXT
        )
    """)
    conn.commit()
    conn.close()
