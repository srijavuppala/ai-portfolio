"""Compare base model vs fine-tuned model on task-specific benchmarks."""
import os, json
from openai import OpenAI
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()
judge = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

TEST_CASES = [
    {"input": "I was charged twice this month", "expected_category": "billing"},
    {"input": "App won't open after latest update", "expected_category": "technical"},
    {"input": "Need to update my billing address", "expected_category": "account"},
    {"input": "Can I get a refund for unused months?", "expected_category": "billing"},
]

def evaluate_model(model_fn, label: str) -> dict:
    correct, total = 0, 0
    for tc in TEST_CASES:
        output = model_fn(tc["input"])
        # Use GPT-4 as judge
        j = judge.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role":"user","content":f"Does this response correctly identify the category as '{tc['expected_category']}'? Answer yes or no.\nResponse: {output}"}]
        )
        if "yes" in j.choices[0].message.content.lower():
            correct += 1
        total += 1
    acc = correct / total
    print(f"[{label}] Accuracy: {acc:.1%} ({correct}/{total})")
    return {"label": label, "accuracy": acc, "correct": correct, "total": total}

def baseline_fn(email: str) -> str:
    r = judge.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"system","content":"Classify email: billing|technical|account|general"},
                  {"role":"user","content":email}]
    )
    return r.choices[0].message.content

if __name__ == "__main__":
    print("Evaluating baseline (GPT-4o-mini zero-shot)...")
    baseline = evaluate_model(baseline_fn, "Baseline GPT-4o-mini")
    print("\nTo evaluate fine-tuned model, load it and call evaluate_model(your_fn, 'Fine-tuned')")
    print("See src/serve.py for loading the fine-tuned model.")
