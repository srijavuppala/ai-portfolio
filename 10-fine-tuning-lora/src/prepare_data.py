"""Prepare and validate training data."""
import json
from pathlib import Path

def format_example(instruction: str, input_text: str, output: str) -> dict:
    """Format as Alpaca instruction-following format."""
    prompt = f"### Instruction:\n{instruction}\n\n### Input:\n{input_text}\n\n### Response:\n{output}"
    return {"text": prompt}

def prepare(input_path: str, output_path: str):
    examples = []
    with open(input_path) as f:
        for line in f:
            d = json.loads(line.strip())
            examples.append(format_example(d["instruction"], d["input"], d["output"]))
    
    with open(output_path, "w") as f:
        for ex in examples:
            f.write(json.dumps(ex) + "\n")
    print(f"Prepared {len(examples)} examples → {output_path}")
    return examples

if __name__ == "__main__":
    prepare("data/train.jsonl", "data/train_formatted.jsonl")
    prepare("data/val.jsonl",   "data/val_formatted.jsonl")
