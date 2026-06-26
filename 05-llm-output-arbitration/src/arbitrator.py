"""Orchestrates critics and synthesizes verdict."""
import os, sqlite3, json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from critics import accuracy_critic, logic_critic, completeness_critic, Critique
from dotenv import load_dotenv

load_dotenv()
DB = Path(__file__).parent.parent / "arbitrations.db"

SEVERITY_WEIGHT = {"high": 3, "medium": 2, "low": 1}

def init_db():
    c = sqlite3.connect(DB)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS arbitrations(
        id INTEGER PRIMARY KEY, ts TEXT, question TEXT,
        output TEXT, overall_score REAL, status TEXT, verdict TEXT);
    CREATE TABLE IF NOT EXISTS critiques(
        arb_id INT, dimension TEXT, score INT, confidence INT, issues TEXT);
    """)
    c.commit(); c.close()

def synthesize(critiques: list[Critique]) -> dict:
    # Weighted average (confidence-weighted)
    total_weight = sum(c.confidence for c in critiques)
    weighted_score = sum(c.score * c.confidence for c in critiques) / total_weight if total_weight else 3.0

    # Collect all issues sorted by severity
    all_issues = []
    for c in critiques:
        for issue in c.issues:
            all_issues.append({
                "dimension": c.dimension,
                "quote": issue.quote,
                "problem": issue.problem,
                "severity": issue.severity,
                "weight": SEVERITY_WEIGHT.get(issue.severity, 1),
            })
    all_issues.sort(key=lambda x: -x["weight"])

    # Detect cross-model agreement
    agreements, disagreements = [], []
    scores = {c.dimension: c.score for c in critiques}
    for a, b in [("accuracy","logic"), ("logic","completeness"), ("accuracy","completeness")]:
        if a in scores and b in scores:
            diff = abs(scores[a] - scores[b])
            pair = f"{a} vs {b}"
            (agreements if diff <= 1 else disagreements).append(pair)

    status = "APPROVED" if weighted_score >= 4.0 else ("REVIEW" if weighted_score >= 2.5 else "REJECTED")
    return {
        "overall_score": round(weighted_score, 2),
        "status": status,
        "scores": scores,
        "top_issues": all_issues[:5],
        "agreements": agreements,
        "disagreements": disagreements,
    }

def arbitrate(question: str, output: str) -> dict:
    init_db()
    # Run all critics in parallel
    with ThreadPoolExecutor(max_workers=3) as ex:
        f_acc  = ex.submit(accuracy_critic, output, question)
        f_log  = ex.submit(logic_critic, output, question)
        f_comp = ex.submit(completeness_critic, output, question)
        critiques = [f_acc.result(), f_log.result(), f_comp.result()]

    verdict = synthesize(critiques)

    from datetime import datetime
    c = sqlite3.connect(DB)
    c.execute("INSERT INTO arbitrations(ts,question,output,overall_score,status,verdict) VALUES(datetime('now'),?,?,?,?,?)",
              (question, output[:500], verdict["overall_score"], verdict["status"], json.dumps(verdict)))
    arb_id = c.lastrowid
    for critique in critiques:
        c.execute("INSERT INTO critiques VALUES(?,?,?,?,?)",
                  (arb_id, critique.dimension, critique.score, critique.confidence,
                   json.dumps([i.dict() for i in critique.issues])))
    c.commit(); c.close()

    return {"arb_id": arb_id, **verdict, "critiques": [
        {"dimension": cr.dimension, "score": cr.score, "confidence": cr.confidence,
         "issues": [i.dict() for i in cr.issues]} for cr in critiques
    ]}
