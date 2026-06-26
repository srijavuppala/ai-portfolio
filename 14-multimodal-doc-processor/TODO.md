# Project 14: Multi-Modal Document Processor with OCR, LLM Extraction, and Validation

## What You're Building
An end-to-end document processing pipeline accepting PDF/image/scan, performing OCR, extracting structured data with LLMs, validating against business rules, with human-in-the-loop review for low-confidence results.

## Phases & Tasks

### Phase 1: Document Ingestion & OCR (Day 1–3)
- [ ] Multi-format ingestor: PDF (PyMuPDF), image (PIL), scanned docs
- [ ] Tesseract OCR for text extraction
- [ ] Ensemble OCR: run Tesseract + cloud OCR (Google Vision or AWS Textract), character-level reconciliation
- [ ] Vision model fallback: GPT-4o vision for handwriting/complex layouts
- [ ] Layout preservation: tables, columns, headers, line items

### Phase 2: LLM Extraction (Day 3–6)
- [ ] Document type classifier: invoice, contract, report, correspondence
- [ ] Type-specific extraction schemas (Pydantic models):
  - Invoice: vendor, date, amount, line items, payment terms
  - Contract: parties, effective date, termination clauses
- [ ] Extraction prompt with few-shot examples per document type
- [ ] Confidence scoring per extracted field

### Phase 3: Business Rule Validation (Day 6–9)
- [ ] Rule engine: configurable rules per document type (e.g., "date must be in future", "amount > 0")
- [ ] Cross-field validation: do line items sum to total? Are all required fields present?
- [ ] Anomaly detection: compare vs. historical data for that source/vendor
- [ ] Validation report: per-field result (pass/fail/warning)

### Phase 4: Human-in-the-Loop Review (Day 9–11)
- [ ] Low-confidence routing: fields below threshold → human review queue
- [ ] Review UI: display original document + extracted fields side by side
- [ ] Inline field correction with confidence feedback
- [ ] Learning loop: corrections feed back into few-shot examples

### Phase 5: Analytics & API (Day 11–13)
- [ ] Processing pipeline API: `POST /process` (upload doc, get results)
- [ ] Dashboard: auto-approved %, review queue length, accuracy by doc type
- [ ] Webhook support: notify downstream systems on completion
- [ ] Bulk processing: queue-based for high volume

### Phase 6: Polish (Day 13–14)
- [ ] Demo with real invoice PDFs + scanned contracts
- [ ] Headline: "X% auto-approval rate, Y% accuracy, reduces manual processing by Z hours"

## APIs Needed
| API | Purpose | Free Tier? |
|-----|---------|-----------|
| OpenAI GPT-4o Vision | Complex document OCR fallback | $5 credit |
| OpenAI GPT-4o | Structured extraction | $5 credit |
| Google Vision API (optional) | OCR ensemble | $300 credit |
| AWS Textract (optional) | OCR ensemble | 1000 pages free/month |
| Tesseract (local) | Primary OCR | Free OSS |
| PyMuPDF | PDF parsing | Free OSS |

## How to Test
```bash
# Process a document
curl -X POST http://localhost:8000/process \
  -F "file=@invoice.pdf" \
  -F "type=invoice"

# Returns:
{
  "document_type": "invoice",
  "fields": {"vendor": "Acme Corp", "amount": 1250.00, ...},
  "confidence": 0.94,
  "validation": {"passed": true, "warnings": []},
  "review_required": false
}
```

## How to Deploy
- **Local**: `docker-compose up` with Tesseract included in image
- **Cloud**: Railway or Fly.io
- Storage: S3-compatible (MinIO locally, AWS S3 in prod) for document files
- Queue: Redis + Celery for async bulk processing

## Portfolio Talking Point
"I built a document processing pipeline with OCR ensemble, LLM extraction, and business rule validation — auto-approving 85% of documents without human review while catching anomalies the rules would miss."
