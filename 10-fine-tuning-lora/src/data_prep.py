"""
Dataset preparation pipeline for LoRA fine-tuning.

Pipeline:
  1. load_and_validate(path)   — load JSONL, check required fields
  2. compute_stats(data)       — token estimates, length distributions
  3. split_dataset(data)       — stratified train/val split
  4. format_for_training(ex)   — Alpaca-style prompt template
  5. save_splits(train, val)   — write data/train.jsonl and data/val.jsonl
"""
import json
import random
import re
from collections import Counter
from pathlib import Path
from typing import Optional

REQUIRED_FIELDS = {"instruction", "input", "output"}
DATA_DIR = Path(__file__).parent.parent / "data"

ALPACA_TEMPLATE = (
    "### Instruction:\n{instruction}\n\n"
    "### Input:\n{input}\n\n"
    "### Response:\n{output}"
)


# ── 1. Load & validate ──────────────────────────────────────────────────────

def load_and_validate(path: str) -> list[dict]:
    """
    Load a JSONL file and validate that every record contains
    'instruction', 'input', and 'output' fields.

    Raises ValueError listing all invalid line numbers.
    Returns list of validated records.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")

    records = []
    errors = []
    with open(p, encoding="utf-8") as fh:
        for lineno, raw in enumerate(fh, start=1):
            raw = raw.strip()
            if not raw:
                continue
            try:
                record = json.loads(raw)
            except json.JSONDecodeError as exc:
                errors.append(f"  line {lineno}: JSON parse error — {exc}")
                continue
            missing = REQUIRED_FIELDS - set(record.keys())
            if missing:
                errors.append(f"  line {lineno}: missing fields {missing}")
            else:
                records.append(record)

    if errors:
        raise ValueError(
            f"Validation failed for {path} ({len(errors)} error(s)):\n" + "\n".join(errors)
        )

    print(f"Loaded {len(records)} valid records from {path}")
    return records


# ── 2. Statistics ────────────────────────────────────────────────────────────

def _estimate_tokens(text: str) -> int:
    """Rough token estimate: ~4 chars per token (GPT-style)."""
    return max(1, len(text) // 4)


def compute_stats(data: list[dict]) -> dict:
    """
    Compute dataset statistics:
      - record count
      - avg / max / min lengths for instruction, input, output
      - estimated token counts
      - vocabulary size (unique words in outputs)
    """
    if not data:
        return {}

    inst_lens = [len(r["instruction"]) for r in data]
    inp_lens = [len(r["input"]) for r in data]
    out_lens = [len(r["output"]) for r in data]

    total_tokens = sum(
        _estimate_tokens(r["instruction"] + r["input"] + r["output"]) for r in data
    )

    all_words = []
    for r in data:
        all_words.extend(re.findall(r"\w+", r["output"].lower()))
    vocab_size = len(set(all_words))
    top_words = Counter(all_words).most_common(10)

    def _stats(lens):
        return {
            "avg": round(sum(lens) / len(lens), 1),
            "min": min(lens),
            "max": max(lens),
        }

    stats = {
        "record_count": len(data),
        "instruction_length": _stats(inst_lens),
        "input_length": _stats(inp_lens),
        "output_length": _stats(out_lens),
        "estimated_total_tokens": total_tokens,
        "avg_tokens_per_example": round(total_tokens / len(data), 1),
        "vocabulary_size": vocab_size,
        "top_output_words": top_words,
    }

    print(f"\nDataset statistics ({len(data)} records):")
    print(f"  Avg instruction length : {stats['instruction_length']['avg']} chars")
    print(f"  Avg input length       : {stats['input_length']['avg']} chars")
    print(f"  Avg output length      : {stats['output_length']['avg']} chars")
    print(f"  Estimated total tokens : {total_tokens:,}")
    print(f"  Avg tokens/example     : {stats['avg_tokens_per_example']}")
    print(f"  Vocabulary size        : {vocab_size:,} unique words")
    return stats


# ── 3. Split ─────────────────────────────────────────────────────────────────

def split_dataset(
    data: list[dict],
    train_pct: float = 0.8,
    seed: int = 42,
) -> tuple[list[dict], list[dict]]:
    """
    Shuffle and split into train/val sets.
    Returns (train_set, val_set).
    """
    if not 0 < train_pct < 1:
        raise ValueError(f"train_pct must be in (0, 1), got {train_pct}")
    shuffled = data[:]
    random.seed(seed)
    random.shuffle(shuffled)
    split_idx = int(len(shuffled) * train_pct)
    train, val = shuffled[:split_idx], shuffled[split_idx:]
    print(f"Split: {len(train)} train / {len(val)} val ({train_pct:.0%} / {1-train_pct:.0%})")
    return train, val


# ── 4. Format ────────────────────────────────────────────────────────────────

def format_for_training(example: dict, include_response: bool = True) -> dict:
    """
    Apply the Alpaca-style instruction template.
    Returns a dict with a single 'text' key ready for SFTTrainer.
    """
    text = ALPACA_TEMPLATE.format(
        instruction=example["instruction"],
        input=example["input"],
        output=example["output"] if include_response else "",
    )
    return {"text": text}


# ── 5. Save ──────────────────────────────────────────────────────────────────

def save_splits(
    train: list[dict],
    val: list[dict],
    out_dir: Optional[str] = None,
    apply_template: bool = True,
) -> tuple[Path, Path]:
    """
    Format and write train/val splits to JSONL files.
    Default output directory: data/ relative to project root.
    Returns (train_path, val_path).
    """
    out = Path(out_dir) if out_dir else DATA_DIR
    out.mkdir(parents=True, exist_ok=True)

    train_path = out / "train.jsonl"
    val_path = out / "val.jsonl"

    def _write(records, path):
        formatter = format_for_training if apply_template else lambda x: x
        with open(path, "w", encoding="utf-8") as fh:
            for r in records:
                fh.write(json.dumps(formatter(r)) + "\n")
        print(f"Wrote {len(records)} records to {path}")

    _write(train, train_path)
    _write(val, val_path)
    return train_path, val_path


# ── Full pipeline ─────────────────────────────────────────────────────────────

def run_pipeline(
    input_path: str,
    train_pct: float = 0.8,
    out_dir: Optional[str] = None,
    seed: int = 42,
) -> dict:
    """
    End-to-end pipeline:
      load → validate → stats → split → format → save
    Returns stats dict.
    """
    data = load_and_validate(input_path)
    stats = compute_stats(data)
    train, val = split_dataset(data, train_pct=train_pct, seed=seed)
    train_path, val_path = save_splits(train, val, out_dir=out_dir)
    stats["train_path"] = str(train_path)
    stats["val_path"] = str(val_path)
    stats["train_count"] = len(train)
    stats["val_count"] = len(val)
    return stats


if __name__ == "__main__":
    import sys

    input_file = sys.argv[1] if len(sys.argv) > 1 else str(DATA_DIR / "train.jsonl")
    print(f"Running data prep pipeline on: {input_file}")
    try:
        result = run_pipeline(input_file)
        print(f"\nPipeline complete.")
        print(f"  Train: {result['train_path']} ({result['train_count']} records)")
        print(f"  Val:   {result['val_path']} ({result['val_count']} records)")
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}")
        sys.exit(1)
