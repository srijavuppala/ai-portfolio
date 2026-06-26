"""Email classifier — the LLM feature under test."""
import os, json, yaml, asyncio, time
from pathlib import Path
from openai import AsyncOpenAI
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()
client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

class ClassificationResult(BaseModel):
    category: str
    summary: str
    confidence: float
    latency_ms: float = 0.0
    prompt_tokens: int = 0
    completion_tokens: int = 0

def load_prompt(version: str = "v1.0") -> str:
    path = Path(__file__).parent.parent / "prompts" / f"{version}.yaml"
    return yaml.safe_load(path.read_text())["system_prompt"]

async def classify_email(email_text: str, prompt_version: str = "v1.0") -> ClassificationResult:
    system_prompt = load_prompt(prompt_version)
    t0 = asyncio.get_event_loop().time()
    resp = await client.chat.completions.create(
        model=os.getenv("EVAL_MODEL", "gpt-4o-mini"),
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": email_text}
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )
    latency = (asyncio.get_event_loop().time() - t0) * 1000
    data = json.loads(resp.choices[0].message.content)
    return ClassificationResult(
        category=data["category"],
        summary=data.get("summary", ""),
        confidence=data.get("confidence", 1.0),
        latency_ms=latency,
        prompt_tokens=resp.usage.prompt_tokens,
        completion_tokens=resp.usage.completion_tokens,
    )
