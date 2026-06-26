"""
Base vs fine-tuned model comparison.

Uses GPT-4o-mini as an impartial judge to score responses from both models
on a set of test prompts, then reports win/tie/loss rates.

Usage:
  python src/compare.py                        # uses built-in test prompts
  python src/compare.py --prompts prompts.txt  # one prompt per line
  python src/compare.py --mock                 # mock mode (no GPU or API needed)
"""
import os
import json
import argparse
import textwrap
from pathlib import Path
from typing import Callable
from dotenv import load_dotenv

load_dotenv()

DEFAULT_TEST_PROMPTS = [
    "Classify this customer email: 'I was charged twice this month and need a refund.'",
    "Classify this customer email: 'The app crashes every time I try to log in after the latest update.'",
    "Classify this customer email: 'I need to change the credit card on file for my subscription.'",
    "Classify this customer email: 'How do I export my data before I cancel my account?'",
    "Classify this customer email: 'Your service has been down for 3 hours and I'm losing business.'",
    "Classify this customer email: 'Can I get a pro-rated refund for the remaining days this month?'",
    "Classify this customer email: 'I forgot my password and the reset email isn't arriving.'",
    "Classify this customer email: 'I want to upgrade my plan to access the API.'",
]

JUDGE_PROMPT = """You are an expert evaluator for customer-support AI systems.
Rate the following response to a customer email classification task on a scale of 1 to 5:

1 = Completely wrong or unhelpful
2 = Mostly wrong or very incomplete
3 = Partially correct but missing key details
4 = Correct with minor issues
5 = Fully correct, clear, and helpful

Prompt given to the model:
{prompt}

Model response:
{response}

Reply with ONLY a single integer between 1 and 5. No explanation."""


# ── Model wrappers ────────────────────────────────────────────────────────────

def make_openai_fn(model: str = "gpt-4o-mini", system: str = "") -> Callable[[str], str]:
    """Return a callable that queries an OpenAI model."""
    from openai import OpenAI
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    def fn(prompt: str) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        r = client.chat.completions.create(model=model, messages=messages, max_tokens=256)
        return r.choices[0].message.content.strip()

    fn.__name__ = model
    return fn


def make_local_fn(model_path: str, base_model: str = "microsoft/phi-2") -> Callable[[str], str]:
    """Return a callable that queries a local fine-tuned model."""
    try:
        from transformers import AutoModelForCausalLM, AutoTokenizer
        from peft import PeftModel
        import torch

        print(f"Loading fine-tuned model from {model_path}...")
        tokenizer = AutoTokenizer.from_pretrained(base_model)
        base = AutoModelForCausalLM.from_pretrained(base_model, device_map="auto")
        model = PeftModel.from_pretrained(base, model_path)
        model.eval()
        print("Fine-tuned model loaded.")

        def fn(prompt: str) -> str:
            full = f"### Input:\n{prompt}\n\n### Response:\n"
            inputs = tokenizer(full, return_tensors="pt")
            with torch.no_grad():
                outputs = model.generate(**inputs, max_new_tokens=128, temperature=0.1, do_sample=False)
            text = tokenizer.decode(outputs[0], skip_special_tokens=True)
            return text.split("### Response:")[-1].strip()

        fn.__name__ = f"finetuned:{model_path}"
        return fn

    except ImportError as exc:
        raise ImportError(f"GPU dependencies not installed: {exc}. Run: pip install transformers peft torch")


def make_mock_fn(label: str, base_score: float = 0.7) -> Callable[[str], str]:
    """Return a deterministic mock function for testing without GPU or API."""
    import random
    rng = random.Random(hash(label))
    categories = ["billing", "technical", "account", "general", "cancellation"]

    def fn(prompt: str) -> str:
        # Slightly different quality depending on label
        quality = base_score + rng.uniform(-0.1, 0.1)
        cat = rng.choice(categories)
        if quality > 0.75:
            return f"Category: {cat}\nConfidence: high\nThis appears to be a {cat} inquiry."
        else:
            return f"I think this is about {cat}."

    fn.__name__ = label
    return fn


# ── Judging ───────────────────────────────────────────────────────────────────

def judge_response(prompt: str, response: str, judge_client) -> int:
    """Score a single response using GPT-4o-mini as judge. Returns 1-5."""
    try:
        r = judge_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "user", "content": JUDGE_PROMPT.format(prompt=prompt, response=response)}
            ],
            max_tokens=5,
            temperature=0,
        )
        raw = r.choices[0].message.content.strip()
        score = int(raw[0])
        return max(1, min(5, score))
    except Exception:
        return 3  # neutral fallback


# ── Comparison ────────────────────────────────────────────────────────────────

def compare_models(
    base_fn: Callable[[str], str],
    finetuned_fn: Callable[[str], str],
    test_prompts: list[str],
    use_judge: bool = True,
    mock_judge: bool = False,
) -> dict:
    """
    Run both model functions over `test_prompts`.
    Score each response with GPT-4o-mini judge (or mock scorer).
    Returns win/tie/loss breakdown and per-prompt detail.
    """
    judge_client = None
    if use_judge and not mock_judge:
        from openai import OpenAI
        judge_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    results = []
    base_wins = tie = ft_wins = 0

    print(f"\nComparing '{getattr(base_fn, '__name__', 'base')}' vs "
          f"'{getattr(finetuned_fn, '__name__', 'finetuned')}' "
          f"on {len(test_prompts)} prompts...\n")

    for i, prompt in enumerate(test_prompts, 1):
        base_resp = base_fn(prompt)
        ft_resp = finetuned_fn(prompt)

        if mock_judge:
            import random
            rng = random.Random(i)
            base_score = rng.randint(2, 4)
            ft_score = rng.randint(3, 5)
        elif judge_client:
            base_score = judge_response(prompt, base_resp, judge_client)
            ft_score = judge_response(prompt, ft_resp, judge_client)
        else:
            base_score = ft_score = 3

        if ft_score > base_score:
            outcome = "finetuned_wins"
            ft_wins += 1
        elif base_score > ft_score:
            outcome = "base_wins"
            base_wins += 1
        else:
            outcome = "tie"
            tie += 1

        results.append({
            "prompt_index": i,
            "prompt": prompt[:80] + "..." if len(prompt) > 80 else prompt,
            "base_response": base_resp,
            "finetuned_response": ft_resp,
            "base_score": base_score,
            "finetuned_score": ft_score,
            "outcome": outcome,
        })

        print(f"  [{i:02d}] base={base_score}/5  finetuned={ft_score}/5  → {outcome}")

    total = len(test_prompts)
    summary = {
        "total_prompts": total,
        "finetuned_wins": ft_wins,
        "ties": tie,
        "base_wins": base_wins,
        "finetuned_win_rate": round(ft_wins / total * 100, 1),
        "tie_rate": round(tie / total * 100, 1),
        "base_win_rate": round(base_wins / total * 100, 1),
        "avg_base_score": round(sum(r["base_score"] for r in results) / total, 2),
        "avg_finetuned_score": round(sum(r["finetuned_score"] for r in results) / total, 2),
        "per_prompt": results,
    }
    return summary


def print_comparison_table(summary: dict):
    """Print a side-by-side comparison table to stdout."""
    print("\n" + "=" * 80)
    print("MODEL COMPARISON RESULTS")
    print("=" * 80)
    print(f"  Fine-tuned wins : {summary['finetuned_wins']}/{summary['total_prompts']} "
          f"({summary['finetuned_win_rate']}%)")
    print(f"  Ties            : {summary['ties']}/{summary['total_prompts']} "
          f"({summary['tie_rate']}%)")
    print(f"  Base wins       : {summary['base_wins']}/{summary['total_prompts']} "
          f"({summary['base_win_rate']}%)")
    print(f"  Avg base score  : {summary['avg_base_score']}/5")
    print(f"  Avg FT score    : {summary['avg_finetuned_score']}/5")
    print("=" * 80)
    print(f"\n{'#':>3}  {'Base':>5}  {'FT':>5}  {'Outcome':<16}  Prompt")
    print("-" * 80)
    for r in summary["per_prompt"]:
        outcome_label = {
            "finetuned_wins": "FT wins",
            "base_wins": "Base wins",
            "tie": "Tie",
        }.get(r["outcome"], r["outcome"])
        prompt_short = textwrap.shorten(r["prompt"], width=45, placeholder="...")
        print(f"{r['prompt_index']:>3}  {r['base_score']:>5}  {r['finetuned_score']:>5}  "
              f"{outcome_label:<16}  {prompt_short}")
    print("=" * 80)


def save_results(summary: dict, out_path: str = "comparison_results.json"):
    path = Path(out_path)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)
    print(f"\nResults saved to {path}")


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Compare base vs fine-tuned model")
    parser.add_argument("--prompts", help="Path to prompts file (one per line)")
    parser.add_argument("--model-path", default="./outputs/lora_r16", help="Fine-tuned model path")
    parser.add_argument("--base-model", default="microsoft/phi-2", help="Base HuggingFace model name")
    parser.add_argument("--mock", action="store_true", help="Use mock models (no GPU/API required)")
    parser.add_argument("--no-judge", action="store_true", help="Skip LLM judge (all scores = 3)")
    parser.add_argument("--out", default="comparison_results.json", help="Output JSON path")
    args = parser.parse_args()

    # Load prompts
    if args.prompts:
        prompts = Path(args.prompts).read_text().strip().splitlines()
        prompts = [p.strip() for p in prompts if p.strip()]
    else:
        prompts = DEFAULT_TEST_PROMPTS

    # Build model functions
    if args.mock:
        print("Running in mock mode — no GPU or API calls made.")
        base_fn = make_mock_fn("base-gpt4o-mini", base_score=0.65)
        ft_fn = make_mock_fn("finetuned-lora", base_score=0.80)
        mock_judge = True
    else:
        system_prompt = (
            "You are a customer support classifier. "
            "Classify the email into one of: billing, technical, account, general, cancellation."
        )
        base_fn = make_openai_fn("gpt-4o-mini", system=system_prompt)
        base_fn.__name__ = "gpt-4o-mini (base)"
        if Path(args.model_path).exists():
            ft_fn = make_local_fn(args.model_path, base_model=args.base_model)
        else:
            print(f"Fine-tuned model not found at {args.model_path}. Using second OpenAI call as stand-in.")
            ft_fn = make_openai_fn("gpt-4o-mini", system=system_prompt + " Provide detailed reasoning.")
            ft_fn.__name__ = "gpt-4o-mini (detailed)"
        mock_judge = False

    summary = compare_models(
        base_fn,
        ft_fn,
        prompts,
        use_judge=not args.no_judge,
        mock_judge=args.mock,
    )
    print_comparison_table(summary)
    save_results(summary, args.out)


if __name__ == "__main__":
    main()
