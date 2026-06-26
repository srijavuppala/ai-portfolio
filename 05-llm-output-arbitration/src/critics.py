"""Three specialized critic agents."""
import os, json
from openai import OpenAI
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

class Issue(BaseModel):
    quote: str; problem: str; severity: str  # low|medium|high

class Critique(BaseModel):
    dimension: str; score: int; issues: list[Issue]; confidence: int

def _critique(system: str, output: str, question: str, model: str = "gpt-4o-mini") -> Critique:
    r = client.chat.completions.create(
        model=model,
        messages=[
            {"role":"system","content":system},
            {"role":"user","content":f"Question: {question}\n\nAnswer to evaluate:\n{output}"}
        ],
        response_format={"type":"json_object"},
    )
    data = json.loads(r.choices[0].message.content)
    issues = [Issue(**i) for i in data.get("issues",[])]
    return Critique(dimension=data["dimension"], score=data["score"], issues=issues, confidence=data.get("confidence",3))

ACCURACY_SYS = """You are a Factual Accuracy Critic. Check if claims are verifiable and internally consistent.
Return JSON: {"dimension":"accuracy","score":1-5,"issues":[{"quote":"...","problem":"...","severity":"low|medium|high"}],"confidence":1-5}"""

LOGIC_SYS = """You are a Logical Consistency Critic. Check if reasoning follows and conclusions are supported.
Return JSON: {"dimension":"logic","score":1-5,"issues":[{"quote":"...","problem":"...","severity":"low|medium|high"}],"confidence":1-5}"""

COMPLETENESS_SYS = """You are a Completeness Critic. Check if the response addresses all parts of the question.
Return JSON: {"dimension":"completeness","score":1-5,"issues":[{"quote":"...","problem":"...","severity":"low|medium|high"}],"confidence":1-5}"""

def accuracy_critic(output: str, question: str) -> Critique:
    return _critique(ACCURACY_SYS, output, question, "gpt-4o-mini")

def logic_critic(output: str, question: str) -> Critique:
    return _critique(LOGIC_SYS, output, question, "gpt-4o-mini")

def completeness_critic(output: str, question: str) -> Critique:
    return _critique(COMPLETENESS_SYS, output, question, "gpt-4o-mini")
