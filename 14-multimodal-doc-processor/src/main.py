"""FastAPI document processing pipeline."""
import os, tempfile
from fastapi import FastAPI, UploadFile, File
from ocr import extract_text
from extractor import extract
from validator import validate
from dotenv import load_dotenv
load_dotenv()

app = FastAPI(title="Multimodal Document Processor")

@app.post("/process")
async def process(file: UploadFile = File(...)):
    suffix = "." + file.filename.split(".")[-1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await file.read()); tmp_path = tmp.name
    
    text, method = extract_text(tmp_path)
    extracted, confidence = extract(text)
    validation = validate(extracted.get("data",{}), extracted.get("type","invoice"))
    
    return {
        "filename": file.filename, "ocr_method": method,
        "document_type": extracted.get("type"),
        "extracted": extracted.get("data"),
        "confidence": confidence,
        "validation": validation,
        "review_required": confidence < 0.8 or not validation["passed"],
    }

@app.post("/process-text")
async def process_text(text: str, doc_type: str = None):
    extracted, confidence = extract(text, doc_type)
    validation = validate(extracted.get("data",{}), extracted.get("type","invoice"))
    return {"document_type": extracted.get("type"), "extracted": extracted.get("data"),
            "confidence": confidence, "validation": validation,
            "review_required": confidence < 0.8 or not validation["passed"]}

@app.get("/health")
def health(): return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn; uvicorn.run(app, host="0.0.0.0", port=8000)
