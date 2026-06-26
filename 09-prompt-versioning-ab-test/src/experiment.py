"""A/B experiment runner with statistical significance testing."""
import hashlib, json, sqlite3, math
from pathlib import Path
from datetime import datetime
from store import DB

def create_experiment(name: str, variants: list[str], weights: list[float] = None,
                      metric: str = "quality_score", min_samples: int = 50, confidence: float = 0.95) -> str:
    if not weights: weights = [1/len(variants)] * len(variants)
    exp_id = hashlib.md5(f"{name}:{datetime.now()}".encode()).hexdigest()[:8]
    c = sqlite3.connect(DB)
    c.execute("INSERT INTO experiments VALUES(?,?,?,?,?,?,?,?,?,?)",
              (exp_id, name, json.dumps(variants), json.dumps(weights),
               metric, min_samples, confidence, "running", datetime.now().isoformat(), None))
    c.commit(); c.close()
    return exp_id

def assign_variant(experiment_id: str, user_id: str) -> str:
    """Consistent hash-based assignment."""
    c = sqlite3.connect(DB)
    row = c.execute("SELECT variants, weights FROM experiments WHERE id=?", (experiment_id,)).fetchone()
    c.close()
    if not row: return None
    variants, weights = json.loads(row[0]), json.loads(row[1])
    h = int(hashlib.md5(f"{experiment_id}:{user_id}".encode()).hexdigest(), 16) % 1000 / 1000
    cumulative = 0.0
    for v, w in zip(variants, weights):
        cumulative += w
        if h < cumulative: return v
    return variants[-1]

def record_observation(experiment_id: str, variant: str, score: float, latency_ms: float = 0):
    c = sqlite3.connect(DB)
    c.execute("INSERT INTO observations(experiment_id,variant,score,latency_ms,ts) VALUES(?,?,?,?,datetime('now'))",
              (experiment_id, variant, score, latency_ms))
    c.commit(); c.close()

def get_results(experiment_id: str) -> dict:
    c = sqlite3.connect(DB)
    exp = c.execute("SELECT * FROM experiments WHERE id=?", (experiment_id,)).fetchone()
    obs = c.execute("SELECT variant, AVG(score) as avg, COUNT(*) as n, AVG(latency_ms) as lat FROM observations WHERE experiment_id=? GROUP BY variant",
                    (experiment_id,)).fetchall()
    c.close()
    if not exp: return {}
    
    results = {}
    for row in obs:
        results[row[0]] = {"avg_score": round(row[1],4), "n": row[2], "avg_latency": round(row[3],1)}
    
    # Two-sample z-test for significance
    winner = None
    if len(results) == 2:
        variants = list(results.keys())
        a, b = results[variants[0]], results[variants[1]]
        if a["n"] > 5 and b["n"] > 5:
            pooled_p = (a["avg_score"]*a["n"] + b["avg_score"]*b["n"]) / (a["n"]+b["n"])
            se = math.sqrt(pooled_p*(1-pooled_p)*(1/a["n"]+1/b["n"]))
            z = abs(a["avg_score"] - b["avg_score"]) / se if se > 0 else 0
            significant = z > 1.96  # 95% confidence
            if significant:
                winner = variants[0] if a["avg_score"] > b["avg_score"] else variants[1]
            results["significance"] = {"z_score": round(z,3), "significant": significant, "winner": winner}
    return {"experiment_id": experiment_id, "status": exp[7], "results": results}
