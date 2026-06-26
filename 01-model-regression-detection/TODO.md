# Project 1: Model Regression Detection System

## What You're Building
A CI/CD pipeline that tests LLM features against a golden dataset on every prompt change, detects quality regressions, and alerts via Slack before bad outputs reach users.

## Phases & Tasks

### Phase 1: LLM Feature Under Test (Day 1–2)
- [ ] Build customer support email classifier (billing/technical/account/general + summary)
- [ ] Store prompts as versioned YAML files in `/prompts` directory
- [ ] Define `PromptConfig` Pydantic dataclass (input: email text, output: JSON)

### Phase 2: Golden Dataset (Day 2–4)
- [ ] Curate 50–100 hand-labeled test cases (real-looking emails)
- [ ] Include edge cases: ambiguous, short, typo-filled, mixed-language, sarcastic
- [ ] Store as versioned JSON with stable IDs, expected outputs, difficulty tags

### Phase 3: Evaluation Engine (Day 4–7)
- [ ] Async test runner: runs all cases through LLM feature
- [ ] Multi-dimensional scoring: exact match, LLM-as-judge (1–5), latency, token usage
- [ ] Comparison logic: diff current vs. previous run
- [ ] Statistical significance: warn at 3% delta, critical at 8% delta

### Phase 4: Alerting & Reporting (Day 7–9)
- [ ] HTML diff report: scorecard, regressed cases side-by-side, trend chart
- [ ] Slack webhook alerts: pass/warn/fail + headline numbers + report link
- [ ] Drift detection: 7-run moving average for slow degradation

### Phase 5: CI/CD Integration (Day 9–11)
- [ ] GitHub Actions workflow: trigger on `/prompts` directory changes
- [ ] Post PR comment with pass/fail, block merge on critical regressions
- [ ] Dockerfile packaging eval runner + golden dataset + reporting layer

### Phase 6: Polish (Day 11–12)
- [ ] Record 3-min Loom walkthrough
- [ ] Write README as internal onboarding docs

## APIs Needed
| API | Purpose | Free Tier? |
|-----|---------|-----------|
| OpenAI API (gpt-4o / gpt-4o-mini) | LLM feature + LLM-as-judge | $5 credit |
| Slack Incoming Webhooks | Alerts | Free |
| GitHub Actions | CI/CD runner | Free (public repos) |

## How to Test
```bash
# Run eval locally
python eval_runner.py --prompt-version v1.2 --dataset golden_dataset.json

# Trigger via GitHub Actions
git push  # modify any file in /prompts/
```

## How to Deploy
1. Push repo to GitHub
2. Add secrets: `OPENAI_API_KEY`, `SLACK_WEBHOOK_URL`
3. GitHub Action auto-runs on PR to `/prompts/*`
4. View HTML report as PR artifact

## Portfolio Talking Point
"I built a CI/CD system for LLM behavior that catches prompt regressions before they reach users — detecting slow drift via moving averages, not just single-run deltas."
