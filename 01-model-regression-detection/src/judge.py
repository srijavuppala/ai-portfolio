"""LLM-as-judge: scores classification quality 1–5 beyond exact match."""
import os, asyncio
from openai import AsyncOpenAI
from dataclasses import dataclass

client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

JUDGE_PROMPT = """You are an expert email classifier evaluator.

Email:
{email}

Expected category: {expected}
Predicted category: {predicted}
Model summary: {summary}

Score the classification on a 1–5 scale:
5 = Perfectly correct category + clear, accurate summary
4 = Correct category, minor summary imprecision
3 = Wrong category but understandable confusion (similar categories), or correct category with poor summary
2 = Wrong category, partially related
1 = Completely wrong category and summary

Respond with JSON only:
{{"score": <1-5>, "reasoning": "<one sentence>"}}"""


@dataclass
class JudgeResult:
    score: int           # 1-5
    reasoning: str
    latency_ms: float


async def judge_case(email: str, expected: str, predicted: str, summary: str) -> JudgeResult:
    """Score one classification result using GPT-4o as judge."""
    import time
    start = time.time()
    try:
        resp = await client.chat.completions.create(
            model="gpt-4o-mini",   # cheap enough for judge
            messages=[{
                "role": "user",
                "content": JUDGE_PROMPT.format(
                    email=email[:500],   # truncate to save tokens
                    expected=expected,
                    predicted=predicted,
                    summary=summary,
                )
            }],
            response_format={"type": "json_object"},
            temperature=0,
            max_tokens=100,
        )
        import json
        data = json.loads(resp.choices[0].message.content)
        return JudgeResult(
            score=int(data.get("score", 3)),
            reasoning=data.get("reasoning", ""),
            latency_ms=(time.time() - start) * 1000,
        )
    except Exception as e:
        return JudgeResult(score=3, reasoning=f"Judge error: {e}", latency_ms=(time.time() - start) * 1000)


async def judge_batch(cases: list[dict]) -> list[JudgeResult]:
    """Judge all cases concurrently (max 5 at a time to avoid rate limits)."""
    sem = asyncio.Semaphore(5)

    async def _judge(c):
        async with sem:
            return await judge_case(
                email=c["email"],
                expected=c["expected"],
                predicted=c["predicted"],
                summary=c.get("summary", ""),
            )

    return await asyncio.gather(*[_judge(c) for c in cases])
