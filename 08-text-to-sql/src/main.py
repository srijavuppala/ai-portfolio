"""FastAPI text-to-SQL service."""
from fastapi import FastAPI
from pydantic import BaseModel
from sql_gen import execute
from db_setup import *  # ensure DB exists

app = FastAPI(title="Text-to-SQL with Guardrails")

class Query(BaseModel):
    question: str

@app.post("/query")
def query(req: Query): return execute(req.question)

@app.get("/schema")
def schema():
    from sql_gen import get_schema
    return {"schema": get_schema()}

if __name__ == "__main__":
    import uvicorn; uvicorn.run(app, host="0.0.0.0", port=8000)
