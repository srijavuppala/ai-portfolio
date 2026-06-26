"""Business rule validation for extracted data."""
from datetime import datetime

INVOICE_RULES = [
    ("vendor_present",   lambda d: bool(d.get("vendor")),                  "Vendor name is required"),
    ("amount_positive",  lambda d: d.get("total_amount", 0) > 0,           "Total amount must be positive"),
    ("has_invoice_num",  lambda d: bool(d.get("invoice_number")),          "Invoice number is required"),
    ("date_valid",       lambda d: _valid_date(d.get("date","")),          "Invoice date must be valid"),
    ("due_after_invoice",lambda d: _due_after_invoice(d),                  "Due date must be after invoice date"),
]

def _valid_date(date_str: str) -> bool:
    if not date_str: return False
    for fmt in ["%Y-%m-%d","%m/%d/%Y","%d/%m/%Y"]:
        try: datetime.strptime(date_str, fmt); return True
        except: pass
    return False

def _due_after_invoice(d: dict) -> bool:
    try:
        inv = datetime.strptime(d.get("date",""), "%Y-%m-%d")
        due = datetime.strptime(d.get("due_date",""), "%Y-%m-%d")
        return due >= inv
    except: return True  # can't validate = pass

def validate(data: dict, doc_type: str = "invoice") -> dict:
    rules = INVOICE_RULES if doc_type == "invoice" else []
    results = []
    for name, fn, msg in rules:
        try:    passed = fn(data)
        except: passed = False
        results.append({"rule": name, "passed": passed, "message": msg if not passed else None})
    passed_all = all(r["passed"] for r in results)
    issues = [r["message"] for r in results if not r["passed"] and r["message"]]
    return {"passed": passed_all, "issues": issues, "rules": results}
