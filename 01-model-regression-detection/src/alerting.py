"""Slack alerting for eval results."""
import os, json, requests
from dotenv import load_dotenv

load_dotenv()
SLACK_WEBHOOK = os.getenv("SLACK_WEBHOOK_URL")

STATUS_EMOJI = {"PASS": "✅", "WARN": "⚠️", "FAIL": "🚨"}
STATUS_COLOR = {"PASS": "#36a64f", "WARN": "#ffa500", "FAIL": "#cc0000"}

def send_slack_alert(result: dict):
    if not SLACK_WEBHOOK:
        print("[Slack] No webhook configured — skipping alert")
        return
    status = result["status"]
    emoji = STATUS_EMOJI.get(status, "ℹ️")
    delta_str = f"{result['delta']:+.1%}" if result["delta"] else "baseline"
    reg = result.get("regressions", [])
    imp = result.get("improvements", [])

    blocks = [
        {"type": "header", "text": {"type": "plain_text", "text": f"{emoji} LLM Eval — {status}"}},
        {"type": "section", "fields": [
            {"type": "mrkdwn", "text": f"*Prompt:* `{result['prompt_version']}`"},
            {"type": "mrkdwn", "text": f"*Model:* `{result['model']}`"},
            {"type": "mrkdwn", "text": f"*Pass Rate:* {result['pass_rate']:.1%} ({result['passed']}/{result['total']})"},
            {"type": "mrkdwn", "text": f"*Delta:* {delta_str}"},
            {"type": "mrkdwn", "text": f"*Regressions:* {', '.join(reg) if reg else 'none'}"},
            {"type": "mrkdwn", "text": f"*Improvements:* {', '.join(imp) if imp else 'none'}"},
        ]},
    ]
    if reg:
        blocks.append({"type": "section", "text": {"type": "mrkdwn",
            "text": f"⛔ *Regressed cases:* {', '.join(f'`{r}`' for r in reg)}"}})

    payload = {"attachments": [{"color": STATUS_COLOR[status], "blocks": blocks}]}
    resp = requests.post(SLACK_WEBHOOK, json=payload)
    print(f"[Slack] Sent alert: {resp.status_code}")

if __name__ == "__main__":
    # Test with a dummy result
    send_slack_alert({"status": "WARN", "prompt_version": "v1.1", "model": "gpt-4o-mini",
                      "pass_rate": 0.88, "passed": 88, "total": 100, "delta": -0.06,
                      "regressions": ["tc005", "tc010"], "improvements": ["tc003"]})
