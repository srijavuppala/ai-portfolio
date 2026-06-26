"""PII detection and redaction for eval dataset safety."""
import re
import json
import hashlib
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Regex patterns — order matters (more specific before less specific)
# ---------------------------------------------------------------------------

_PATTERNS = [
    ("EMAIL",       re.compile(r'\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b')),
    ("PHONE",       re.compile(r'\b(?:\+1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b')),
    ("SSN",         re.compile(r'\b\d{3}-\d{2}-\d{4}\b')),
    ("CREDIT_CARD", re.compile(r'\b(?:4[0-9]{12}(?:[0-9]{3})?|5[1-5][0-9]{14}|3[47][0-9]{13}|6(?:011|5[0-9]{2})[0-9]{12})\b')),
    ("IP_ADDRESS",  re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')),
    ("URL_WITH_TOKEN", re.compile(r'https?://[^\s]*(?:token|key|secret|password|auth)[^\s]*', re.IGNORECASE)),
]

# Placeholder format: [TYPE]
_PLACEHOLDER = "[{pii_type}]"


def _spacy_redact(text: str, findings: list[dict]) -> str:
    """Replace PERSON / ORG / GPE entities using spaCy if available."""
    try:
        import spacy

        # Try to load a small model; fall back silently if not installed
        try:
            nlp = spacy.load("en_core_web_sm")
        except OSError:
            return text  # model not downloaded

        doc = nlp(text)
        # Sort entities by start position descending so replacements don't shift offsets
        entities = sorted(doc.ents, key=lambda e: e.start_char, reverse=True)
        label_map = {"PERSON": "PERSON", "ORG": "ORG", "GPE": "LOCATION", "LOC": "LOCATION"}

        for ent in entities:
            mapped = label_map.get(ent.label_)
            if mapped:
                placeholder = f"[{mapped}]"
                findings.append({"type": mapped, "original": ent.text, "placeholder": placeholder})
                text = text[: ent.start_char] + placeholder + text[ent.end_char :]
    except ImportError:
        pass  # spaCy not installed — regex-only mode
    return text


def redact(text: str, use_ner: bool = True) -> tuple[str, list[dict]]:
    """Redact PII from text.

    Args:
        text:    Input string.
        use_ner: If True, also run spaCy NER (requires ``spacy`` + model).

    Returns:
        Tuple of (redacted_text, findings) where findings is a list of dicts
        with keys ``type``, ``original`` (hashed), and ``placeholder``.
    """
    findings: list[dict] = []

    # Regex pass
    for pii_type, pattern in _PATTERNS:
        placeholder = _PLACEHOLDER.format(pii_type=pii_type)

        def _replace(m, pii_type=pii_type, placeholder=placeholder):
            original_hash = hashlib.sha256(m.group().encode()).hexdigest()[:8]
            findings.append({
                "type": pii_type,
                "original_hash": original_hash,  # store hash, not raw value
                "placeholder": placeholder,
            })
            return placeholder

        text = pattern.sub(_replace, text)

    # NER pass
    if use_ner:
        text = _spacy_redact(text, findings)

    return text, findings


def scan_dataset(path: str) -> list[dict]:
    """Scan a JSONL file for PII risk before dataset inclusion.

    Returns a list of per-entry risk reports. Each entry has:
        - ``line``: 1-based line number
        - ``risk_level``: none / low / medium / high
        - ``pii_types_found``: list of PII type names
        - ``fields_checked``: which JSON keys were scanned
    """
    results = []
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Dataset file not found: {path}")

    with open(p) as fh:
        for lineno, raw in enumerate(fh, start=1):
            raw = raw.strip()
            if not raw:
                continue
            try:
                entry = json.loads(raw)
            except json.JSONDecodeError:
                results.append({"line": lineno, "risk_level": "error", "error": "invalid JSON"})
                continue

            # Scan text fields
            text_fields = {k: v for k, v in entry.items() if isinstance(v, str)}
            all_findings: list[dict] = []
            for field_name, field_val in text_fields.items():
                _, findings = redact(field_val, use_ner=False)  # NER is slow for bulk scan
                for f in findings:
                    f["field"] = field_name
                all_findings.extend(findings)

            pii_types = list({f["type"] for f in all_findings})

            # Risk tier
            high_risk = {"SSN", "CREDIT_CARD"}
            medium_risk = {"EMAIL", "PHONE", "IP_ADDRESS"}
            if any(t in high_risk for t in pii_types):
                risk_level = "high"
            elif any(t in medium_risk for t in pii_types):
                risk_level = "medium"
            elif pii_types:
                risk_level = "low"
            else:
                risk_level = "none"

            results.append({
                "line": lineno,
                "risk_level": risk_level,
                "pii_types_found": pii_types,
                "fields_checked": list(text_fields.keys()),
                "finding_count": len(all_findings),
            })

    return results


def redact_dataset_file(src: str, dst: str) -> dict:
    """Redact all text fields in a JSONL file and write to dst.

    Returns summary stats.
    """
    src_p, dst_p = Path(src), Path(dst)
    total = 0
    redacted_count = 0
    total_findings = 0

    with open(src_p) as fin, open(dst_p, "w") as fout:
        for raw in fin:
            raw = raw.strip()
            if not raw:
                continue
            total += 1
            try:
                entry = json.loads(raw)
            except json.JSONDecodeError:
                fout.write(raw + "\n")
                continue

            entry_findings = []
            for key, val in entry.items():
                if isinstance(val, str):
                    clean, findings = redact(val)
                    entry["key"] = clean
                    entry[key] = clean
                    entry_findings.extend(findings)

            if entry_findings:
                redacted_count += 1
                total_findings += len(entry_findings)

            fout.write(json.dumps(entry) + "\n")

    return {"total_entries": total, "entries_with_pii": redacted_count, "total_replacements": total_findings}


if __name__ == "__main__":
    sample = (
        "Hi, I'm John Smith (john.smith@example.com). "
        "Call me at 555-867-5309. My SSN is 123-45-6789 and "
        "I'm calling from 192.168.1.100."
    )
    clean, findings = redact(sample)
    print("Original :", sample)
    print("Redacted :", clean)
    print("Findings :", findings)
