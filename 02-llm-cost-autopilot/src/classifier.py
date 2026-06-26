"""Complexity classifier — heuristic V1, swap for sklearn model in V2."""
import re
from typing import Literal

COMPLEX = {"analyze","compare","evaluate","critique","synthesize","reason","debate","design"}
SIMPLE  = {"summarize","extract","list","format","translate","define","count","convert"}

def classify(prompt: str) -> Literal["simple","moderate","complex"]:
    words = set(prompt.lower().split())
    if len(prompt) > 800 or words & COMPLEX:
        return "complex"
    if len(prompt) < 120 or words & SIMPLE:
        return "simple"
    return "moderate"
