# Project 10: Fine-Tuning Pipeline with LoRA

## What You're Building
An end-to-end pipeline for LoRA fine-tuning of an open-source model on domain-specific data, with evaluation against base model, experiment tracking, and deployment packaging.

## Phases & Tasks

### Phase 1: Dataset Preparation (Day 1–3)
- [ ] Collect/curate domain-specific dataset (legal, medical, code, customer support — pick one)
- [ ] Format as instruction-response pairs (Alpaca or ChatML format)
- [ ] Clean: remove duplicates, fix formatting, verify correctness
- [ ] 80/10/10 train/val/test split (no data leakage)
- [ ] Build task-specific evaluation criteria

### Phase 2: LoRA Fine-Tuning Setup (Day 3–6)
- [ ] Install: `transformers`, `peft`, `trl`, `bitsandbytes`
- [ ] Base model: Llama 3 8B or Mistral 7B (via Hugging Face)
- [ ] LoRA config: rank (r=16), alpha, target modules, dropout
- [ ] 4-bit quantization with bitsandbytes for memory efficiency
- [ ] Training with SFTTrainer from TRL

### Phase 3: Experiment Tracking (Day 6–9)
- [ ] W&B or MLflow: log hyperparameters, loss curves, eval metrics
- [ ] Checkpoint saving every N steps
- [ ] Hyperparameter sweep: lr, rank, batch size (at least 3 configs)
- [ ] Training run reproducibility: seed everything, log environment

### Phase 4: Evaluation (Day 9–11)
- [ ] Task-specific metrics vs. base model: accuracy, F1, ROUGE, BLEU (pick what fits)
- [ ] LLM-as-judge: GPT-4o blind comparison of base vs. fine-tuned outputs
- [ ] Catastrophic forgetting check: run standard benchmarks on both models
- [ ] Cost analysis: training cost, inference cost comparison

### Phase 5: Packaging & Deployment (Day 11–13)
- [ ] Merge LoRA weights into base model
- [ ] Push to Hugging Face Hub (public or private)
- [ ] Serve with vLLM or Ollama
- [ ] Inference API: FastAPI endpoint mimicking OpenAI format

### Phase 6: Polish (Day 13–14)
- [ ] Training report: before/after metrics with specific numbers
- [ ] Headline: "Fine-tuned Llama 3 8B from X% to Y% on [domain] while retaining Z% general capability"

## APIs Needed
| API | Purpose | Free Tier? |
|-----|---------|-----------|
| Hugging Face Hub | Download base model, push fine-tuned | Free |
| OpenAI GPT-4o | LLM-as-judge evaluation | $5 credit |
| W&B (Weights & Biases) | Experiment tracking | Free tier |
| GPU (RunPod / Lambda / Colab) | Training compute | ~$2–5 for 8B model |

## How to Test
```bash
# Fine-tune
python train.py --config configs/lora_r16.yaml

# Evaluate
python eval.py --base meta-llama/Llama-3-8B --finetuned ./outputs/checkpoint-final

# Serve
python serve.py --model ./outputs/merged
curl http://localhost:8000/v1/chat/completions -d '{"messages": [...]}'
```

## How to Deploy
1. Merge weights: `python merge_lora.py`
2. Push to HF Hub: `huggingface-cli upload my-org/my-model ./merged`
3. Serve with vLLM: `vllm serve my-org/my-model`
4. Or use Ollama locally: `ollama create mymodel -f Modelfile`

## Portfolio Talking Point
"I ran an end-to-end LoRA fine-tuning pipeline with experiment tracking and catastrophic forgetting analysis — demonstrating that fine-tuning improved domain performance by X% while preserving Y% of general capabilities."
