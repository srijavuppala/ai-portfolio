"""Simulate a rollout with quality degradation to demo auto-rollback."""
import requests, random, time

BASE = "http://localhost:8000"
FLAG = "new-summarizer"

# Create flag
requests.post(f"{BASE}/flags", json={"key": FLAG, "rollout_pct": 25, "quality_threshold": 0.8})
print(f"Created flag '{FLAG}' at 25% rollout")

# Simulate observations — experimental degrades after 20 observations
for i in range(50):
    user_id = f"user-{i}"
    resp = requests.get(f"{BASE}/flags/{FLAG}/evaluate", params={"user_id": user_id})
    variant = resp.json()["variant"]
    
    # Simulate quality: baseline=0.9, experimental starts good then degrades
    if variant == "baseline":
        quality = random.gauss(0.9, 0.05)
    else:
        quality = random.gauss(0.85 if i < 20 else 0.65, 0.08)  # degrades after 20
    
    quality = max(0, min(1, quality))
    requests.post(f"{BASE}/flags/{FLAG}/observe",
                  json={"flag_key": FLAG, "variant": variant, "user_id": user_id, "quality_score": quality})
    
    if i % 10 == 9:
        stats = requests.get(f"{BASE}/flags/{FLAG}/stats").json()
        print(f"[{i+1:2d}] quality: {stats.get('quality',{})}")
        if stats.get("flag",{}).get("status") == "paused":
            print("🚨 FLAG AUTO-ROLLED BACK!"); break
    time.sleep(0.1)
