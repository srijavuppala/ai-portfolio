# 🎯 Project 10 — Fine-Tuning Pipeline with LoRA

End-to-end LoRA fine-tuning pipeline: data preparation → training → evaluation vs. base model → deployment. Uses PEFT + TRL for parameter-efficient fine-tuning, GPT-4o-mini as an automated judge to quantify improvement, and supports deployment via Ollama or HuggingFace Hub.

---

## Architecture

```
Raw dataset (JSONL)
        │
        ▼
┌──────────────────────────────────────────┐
│  data_prep.py                             │
│  validate → split (80/20) → stats        │
│  → Alpaca prompt template                 │
│  → train.jsonl + val.jsonl               │
└───────────────────┬──────────────────────┘
                    │
                    ▼
┌──────────────────────────────────────────┐
│  train.py                                 │
│  Load config (configs/lora_r16.yaml)     │
│  Base model + LoRA adapter (PEFT)        │
│  SFTTrainer (TRL)                        │
│  → checkpoint saved to outputs/          │
└───────────────────┬──────────────────────┘
                    │
                    ▼
┌──────────────────────────────────────────┐
│  compare.py                               │
│  Same prompts → base model + fine-tuned  │
│  GPT-4o-mini judges each response 1–5   │
│  → win rate: finetuned X% / ties Y%     │
└───────────────────┬──────────────────────┘
                    │
                    ▼
            Deploy options:
            Ollama (local)
            vLLM (cloud)
            HuggingFace Hub
```

---

## Features

**Data preparation pipeline** in `data_prep.py` validates JSONL format, computes dataset statistics (avg token count, class balance), applies Alpaca-style prompt templates, and produces train/val splits.

**LoRA fine-tuning** via PEFT and TRL's SFTTrainer. Config-driven — edit `configs/lora_r16.yaml` to change rank, learning rate, epochs, target modules, batch size. No code changes needed.

**Training monitor** in `training_monitor.py` plots loss curves from local training logs — works without W&B.

**GPT-4o-mini judge evaluation** in `compare.py` — runs the same test prompts through both models, scores each response 1–5, computes win rate. Shows exactly how much the fine-tuned model improved on the target domain.

**Deployment scripts** for Ollama (local, zero cost) and HuggingFace Hub push.

---

## Setup

```bash
cd 10-fine-tuning-lora
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Add:
#   OPENAI_API_KEY=sk-...   (for GPT-4o-mini judge)
#   HF_TOKEN=hf-...         (for HuggingFace Hub push, optional)
#   WANDB_API_KEY=...        (optional)
```

---

## How to Run

### Step 1 — Prepare data

```bash
python src/data_prep.py --input data/raw_dataset.jsonl
# Validates format, prints stats, creates data/train.jsonl + data/val.jsonl
```

Your JSONL format:
```json
{"instruction": "Classify this email", "input": "Hi, I need help with my order", "output": "support"}
```

### Step 2 — Fine-tune (requires GPU)

```bash
python src/train.py configs/lora_r16.yaml
# Trains on GPU, saves checkpoint to outputs/
```

**No GPU?** Use Google Colab (free T4) or RunPod (~$0.50/hr A100). Upload `data/train.jsonl` and `configs/` to the instance.

### Step 3 — Evaluate vs base model

```bash
python src/compare.py \
  --base meta-llama/Llama-3-8B \
  --finetuned ./outputs/checkpoint-final \
  --test-file data/test_prompts.jsonl
# Output: Fine-tuned wins 73%, Ties 15%, Base wins 12%
```

### Step 4 — View training curves

```bash
python src/training_monitor.py
# Reads outputs/training_log.jsonl, prints ASCII loss curve
```

### Step 5 — Deploy

```bash
# Ollama (local)
ollama create my-model -f Modelfile
ollama run my-model

# HuggingFace Hub
python src/serve.py --push-to-hub my-org/my-fine-tuned-model
```

---

## Testing without a GPU

```bash
# Run data_prep on the sample dataset
python src/data_prep.py --input data/sample.jsonl

# Run the judge evaluation with pre-built responses
python src/compare.py --mock
# Uses hardcoded responses to demonstrate the comparison format
```

---

## GPU Requirements

| Model size | Minimum GPU | Est. training time (1K examples) |
|-----------|-------------|----------------------------------|
| 7B | 16GB VRAM (A10G) | ~20 min |
| 13B | 24GB VRAM (A100) | ~40 min |
| 70B | 80GB VRAM or 2xA100 | ~3 hours |

LoRA dramatically reduces VRAM vs full fine-tuning: a 7B model that would need 56GB trains in 16GB with LoRA r=16.

---

## Deploy

### vLLM (cloud serving)

```bash
pip install vllm
vllm serve my-org/my-fine-tuned-model --port 8000
# OpenAI-compatible API at http://localhost:8000/v1
```

### Docker

```bash
docker build -t lora-trainer .
docker run --gpus all \
  -e OPENAI_API_KEY=sk-... \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/outputs:/app/outputs \
  lora-trainer python src/train.py
```

---

## APIs / Secrets

| Service | Purpose | Cost | Required |
|---------|---------|------|----------|
| OpenAI `gpt-4o-mini` | Judge evaluation (compare.py) | ~$0.01/10 comparisons | ✅ Yes |
| HuggingFace Hub | Model storage + download | Free for public | ⬜ Optional |
| W&B | Experiment tracking | Free tier | ⬜ Optional |
| RunPod / Lambda Labs | GPU compute for training | ~$0.50–2/hr | ⬜ For training |

---

## Project Structure

```
10-fine-tuning-lora/
├── src/
│   ├── train.py              # LoRA training with PEFT + TRL
│   ├── data_prep.py          # Validate, split, format dataset
│   ├── compare.py            # Base vs fine-tuned, GPT-4o-mini judge
│   ├── training_monitor.py   # Loss curve from training logs
│   ├── evaluate.py           # Domain-specific benchmark eval
│   └── serve.py              # HuggingFace Hub push + vLLM deploy
├── configs/
│   └── lora_r16.yaml         # LoRA hyperparameters
├── data/
│   └── sample.jsonl          # Sample training data
├── outputs/                  # Training checkpoints (auto-created)
├── requirements.txt
├── .env.example
└── README.md
```

---

*Part of the AI Engineering Portfolio — 15 production-grade AI projects*
