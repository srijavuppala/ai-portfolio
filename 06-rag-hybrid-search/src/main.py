"""FastAPI RAG service."""
from fastapi import FastAPI, UploadFile, File
from pydantic import BaseModel
import tempfile, os
from rag import answer
from ingest import ingest

app = FastAPI(title="RAG Hybrid Search")

class Query(BaseModel):
    question: str; top_k: int = 4

@app.post("/query")
def query(req: Query): return answer(req.question, req.top_k)

@app.post("/ingest")
async def ingest_file(file: UploadFile = File(...)):
    suffix = os.path.splitext(file.filename)[1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await file.read()); tmp_path = tmp.name
    ingest(tmp_path, source_name=file.filename)
    os.unlink(tmp_path)
    return {"status": "ingested", "file": file.filename}

@app.get("/health")
def health(): return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn; uvicorn.run(app, host="0.0.0.0", port=8000)
