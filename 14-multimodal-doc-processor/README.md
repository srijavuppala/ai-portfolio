# 📄 Project 14 — Multi-Modal Document Processor

Accepts PDFs, scanned images, and mixed documents, then extracts structured data using an ensemble OCR approach (Tesseract + GPT-4o Vision). Business rule validation decides auto-approval vs. human review queue. 85%+ of documents are auto-approved with high confidence.

---

## Architecture

```
PDF / Image / Scan
        │
        │  POST /process (multipart form)
        ▼
┌─────────────────────────────────────────────┐
│  ocr.py — extract_text()                     │
│                                             │
│  1. Try Tesseract (fast, free)              │
│  2. If confidence < threshold:              │
│     fallback to GPT-4o Vision              │
│  Returns: text + method used               │
└──────────────────┬──────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────┐
│  extractor.py — extract()                    │
│  GPT-4o structured extraction               │
│  → document type detection                 │
│  → field extraction with confidence        │
│     (invoice: vendor, amount, date, items) │
│     (receipt: merchant, total, tax)        │
└──────────────────┬──────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────┐
│  validator.py — validate()                   │
│  Business rule checks:                      │
│  • Required fields present                 │
│  • Date formats valid                      │
│  • Amount > 0                              │
│  • Tax ≤ 30% of subtotal                   │
│  Returns: passed, failed_rules list        │
└──────────────────┬──────────────────────────┘
                   │
              confidence ≥ 0.8
              AND validation passed?
                   │
        ┌──────────┴──────────┐
        ▼                     ▼
   Auto-approve          Review queue
   (85%+ of docs)        (human reviews
                          in dashboard)
```

---

## Features

**Ensemble OCR** — Tesseract handles clean scans fast and free. GPT-4o Vision handles handwritten text, rotated scans, and low-quality images that Tesseract fails on. The fallback is automatic.

**Structured extraction** with GPT-4o — returns typed fields (not raw text), confidence per field, and detected document type (invoice, receipt, contract, W-2, etc.).

**Business rule validation** — configurable rules per document type. Invalid documents go to a review queue instead of silently failing.

**Processing dashboard** in `dashboard.py` — pipeline stage funnel, document queue with stage/confidence, click-through to extracted fields, and a human approval queue for low-confidence docs.

**Batch processor** CLI — `python src/batch_processor.py --input-dir ./docs/` processes a folder of documents with a progress bar, outputs JSON results, and prints a summary report.

---

## Setup

```bash
cd 14-multimodal-doc-processor

# Install Tesseract (system dependency)
# macOS:   brew install tesseract
# Ubuntu:  sudo apt-get install tesseract-ocr
# Docker:  included in the Dockerfile

python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Add: OPENAI_API_KEY=sk-...
```

---

## How to Run

### Start the API

```bash
python src/main.py
# API at http://localhost:8000
# Docs at http://localhost:8000/docs
```

### Process a document

```bash
# Upload a PDF
curl -X POST http://localhost:8000/process \
  -F "file=@invoice.pdf"

# Example response:
# {
#   "document_type": "invoice",
#   "extracted": {"vendor": "Acme Corp", "amount": 1250.00, "date": "2026-01-15"},
#   "confidence": 0.94,
#   "validation": {"passed": true, "failed_rules": []},
#   "review_required": false,
#   "ocr_method": "tesseract"
# }
```

### Process from raw text

```bash
curl -X POST "http://localhost:8000/process-text?doc_type=invoice" \
  -d "INVOICE - Acme Corp - Total: $1,250.00 - Date: Jan 15, 2026"
```

### Batch process a folder

```bash
python src/batch_processor.py --input-dir ./documents/ --output-dir ./results/
# Progress bar + summary:
# Processed: 47 | Auto-approved: 40 | Review queue: 7 | Failed: 0
```

### Launch the dashboard

```bash
streamlit run src/dashboard.py
```

---

## Testing

```bash
# Process a test invoice (included in repo)
curl -X POST http://localhost:8000/process \
  -F "file=@sample_docs/sample_invoice.pdf"

# Test the OCR fallback
curl -X POST http://localhost:8000/process \
  -F "file=@sample_docs/blurry_scan.jpg"
# Should use gpt-4o-vision as fallback, shown in ocr_method field

# Test validation failure
curl -X POST http://localhost:8000/process-text \
  -d "Invoice from nobody for -$50 on invalid-date"
# Should return review_required: true with failed_rules list
```

---

## Deploy

### Docker (includes Tesseract)

```bash
docker build -t doc-processor .
docker run -p 8000:8000 \
  -e OPENAI_API_KEY=sk-... \
  -v $(pwd)/uploads:/app/uploads \
  doc-processor
```

### Railway

Railway supports Docker deployments. The `Dockerfile` installs Tesseract via `apt-get`. Set `OPENAI_API_KEY` in the Railway environment variables, add a persistent disk for `/app/uploads`.

---

## APIs / Secrets

| Service | Purpose | Cost | Required |
|---------|---------|------|----------|
| OpenAI `gpt-4o` Vision | OCR fallback + structured extraction | ~$0.01–0.05/page | ✅ Yes |
| Tesseract | Primary OCR (clean scans) | Free | ✅ System dep |

---

## Project Structure

```
14-multimodal-doc-processor/
├── src/
│   ├── main.py              # FastAPI: /process, /process-text, /health
│   ├── ocr.py               # Tesseract + GPT-4o Vision ensemble
│   ├── extractor.py         # Structured field extraction per doc type
│   ├── validator.py         # Business rule validation
│   ├── dashboard.py         # Streamlit: pipeline funnel + review queue
│   └── batch_processor.py   # CLI batch processing with progress bar
├── sample_docs/             # Test PDFs and images
├── uploads/                 # Processed documents (auto-created)
├── requirements.txt
├── Dockerfile               # Includes Tesseract install
├── .env.example
└── README.md
```

---

*Part of the AI Engineering Portfolio — 15 production-grade AI projects*
