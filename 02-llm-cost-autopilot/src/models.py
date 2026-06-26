from dataclasses import dataclass
from typing import Literal

@dataclass
class ModelConfig:
    provider: str; model_id: str; cost_in: float; cost_out: float; tier: str

@dataclass
class Response:
    text: str; in_tok: int; out_tok: int; latency_ms: float; cost_usd: float; model: str; tier: str

REGISTRY = {
    "gpt-4o":        ModelConfig("openai",    "gpt-4o",               5e-6,    15e-6,  "high"),
    "gpt-4o-mini":   ModelConfig("openai",    "gpt-4o-mini",          0.15e-6, 0.6e-6, "medium"),
    "claude-haiku":  ModelConfig("anthropic", "claude-haiku-20240307", 0.25e-6, 1.25e-6,"low"),
}
