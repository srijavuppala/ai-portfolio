"""Structured data extraction from document text using LLMs."""
import os, json
from openai import OpenAI
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

class InvoiceData(BaseModel):
    vendor: str = ""; invoice_number: str = ""; date: str = ""
    due_date: str = ""; total_amount: float = 0.0; currency: str = "USD"
    line_items: list[dict] = []; payment_terms: str = ""

class ContractData(BaseModel):
    parties: list[str] = []; effective_date: str = ""; termination_date: str = ""
    value: float = 0.0; key_clauses: list[str] = []

def classify_document(text: str) -> str:
    r = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role":"user","content":f"Classify document type: invoice|contract|report|correspondence\nReturn only the type word.\n\n{text[:500]}"}]
    )
    return r.choices[0].message.content.strip().lower()

def extract_invoice(text: str) -> tuple[InvoiceData, float]:
    r = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role":"system","content":"Extract invoice data as JSON. Be precise."},
                  {"role":"user","content":f"""Extract from this invoice:
{{
  "vendor": "...", "invoice_number": "...", "date": "YYYY-MM-DD",
  "due_date": "YYYY-MM-DD", "total_amount": 0.0, "currency": "USD",
  "line_items": [{{"description":"...","amount":0.0}}],
  "payment_terms": "..."
}}

Invoice text:
{text}"""}],
        response_format={"type":"json_object"},
    )
    data = json.loads(r.choices[0].message.content)
    try:
        invoice = InvoiceData(**data)
        confidence = 0.95 if invoice.vendor and invoice.total_amount > 0 else 0.6
    except Exception as e:
        invoice = InvoiceData()
        confidence = 0.3
    return invoice, confidence

def extract(text: str, doc_type: str = None) -> tuple[dict, float]:
    if not doc_type:
        doc_type = classify_document(text)
    if "invoice" in doc_type:
        result, conf = extract_invoice(text)
        return {"type": "invoice", "data": result.dict()}, conf
    else:
        return {"type": doc_type, "data": {"raw_text": text[:500]}}, 0.5
