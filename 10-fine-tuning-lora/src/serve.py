"""Serve fine-tuned model via FastAPI (OpenAI-compatible)."""
import os
from fastapi import FastAPI
from pydantic import BaseModel
from pathlib import Path

app = FastAPI(title="Fine-tuned Model Server")

model, tokenizer = None, None

@app.on_event("startup")
def load_model():
    global model, tokenizer
    model_path = os.getenv("MODEL_PATH", "./outputs/lora_r16")
    if not Path(model_path).exists():
        print(f"⚠️  No fine-tuned model at {model_path}. Run python src/train.py first.")
        return
    try:
        from transformers import AutoModelForCausalLM, AutoTokenizer
        from peft import PeftModel
        base = os.getenv("BASE_MODEL", "microsoft/phi-2")
        tokenizer = AutoTokenizer.from_pretrained(base)
        base_model = AutoModelForCausalLM.from_pretrained(base, device_map="auto")
        model = PeftModel.from_pretrained(base_model, model_path)
        model.eval()
        print("✅ Fine-tuned model loaded")
    except Exception as e:
        print(f"❌ Failed to load model: {e}")

class Req(BaseModel):
    messages: list[dict]

@app.post("/v1/chat/completions")
def complete(req: Req):
    if not model:
        return {"error": "Model not loaded. Run training first."}
    prompt = req.messages[-1]["content"]
    inputs = tokenizer(f"### Input:\n{prompt}\n\n### Response:\n", return_tensors="pt")
    outputs = model.generate(**inputs, max_new_tokens=128, temperature=0.1)
    text = tokenizer.decode(outputs[0], skip_special_tokens=True)
    response = text.split("### Response:")[-1].strip()
    return {"choices": [{"message": {"role":"assistant","content":response}}]}

if __name__ == "__main__":
    import uvicorn; uvicorn.run(app, host="0.0.0.0", port=8000)
