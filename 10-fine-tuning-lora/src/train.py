"""LoRA fine-tuning with PEFT + TRL."""
import os, yaml
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

def train(config_path: str = "configs/lora_r16.yaml"):
    cfg = yaml.safe_load(Path(config_path).read_text())
    
    try:
        from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments
        from peft import LoraConfig, get_peft_model
        from trl import SFTTrainer
        from datasets import load_dataset
    except ImportError:
        print("❌ Install GPU deps: pip install transformers peft trl datasets bitsandbytes")
        print("   Then run: python src/train.py")
        return

    print(f"Loading base model: {cfg['base_model']}")
    tokenizer = AutoTokenizer.from_pretrained(cfg["base_model"], trust_remote_code=True)
    tokenizer.pad_token = tokenizer.eos_token
    
    model = AutoModelForCausalLM.from_pretrained(
        cfg["base_model"], device_map="auto", trust_remote_code=True
    )
    
    lora_cfg = LoraConfig(
        r=cfg["lora"]["r"], lora_alpha=cfg["lora"]["lora_alpha"],
        target_modules=cfg["lora"]["target_modules"],
        lora_dropout=cfg["lora"]["lora_dropout"], bias=cfg["lora"]["bias"],
        task_type="CAUSAL_LM"
    )
    model = get_peft_model(model, lora_cfg)
    model.print_trainable_parameters()
    
    dataset = load_dataset("json", data_files={"train": cfg["dataset"], "validation": cfg.get("val_dataset", cfg["dataset"])})
    
    t_cfg = cfg["training"]
    training_args = TrainingArguments(
        output_dir=cfg["output_dir"], num_train_epochs=t_cfg["num_epochs"],
        per_device_train_batch_size=t_cfg["per_device_train_batch_size"],
        gradient_accumulation_steps=t_cfg["gradient_accumulation_steps"],
        learning_rate=t_cfg["learning_rate"], warmup_ratio=t_cfg["warmup_ratio"],
        lr_scheduler_type=t_cfg["lr_scheduler"], logging_steps=t_cfg["logging_steps"],
        save_steps=t_cfg["save_steps"], seed=t_cfg["seed"],
        report_to="wandb" if cfg.get("wandb",{}).get("enabled") else "none",
    )
    
    trainer = SFTTrainer(model=model, args=training_args,
                         train_dataset=dataset["train"], eval_dataset=dataset["validation"],
                         dataset_text_field="text", max_seq_length=t_cfg["max_seq_length"])
    trainer.train()
    trainer.save_model(cfg["output_dir"])
    print(f"✅ Training complete. Model saved to {cfg['output_dir']}")

if __name__ == "__main__":
    import sys
    train(sys.argv[1] if len(sys.argv) > 1 else "configs/lora_r16.yaml")
