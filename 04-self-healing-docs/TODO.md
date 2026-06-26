# Project 4: Self-Healing Technical Documentation

## What You're Building
A GitHub Action that monitors a codebase, detects when code changes make docs inaccurate, and either auto-generates a PR with corrected docs or flags discrepancies for human review.

## Phases & Tasks

### Phase 1: Code-to-Docs Mapping (Day 1–4)
- [ ] Parse codebase: functions, classes, API endpoints, config schemas, CLI commands
- [ ] Parse markdown docs into sections with heading paths
- [ ] Build link graph: heuristic (name matching) + embedding similarity
- [ ] Persist mapping as JSON index in repo

### Phase 2: Change Detection Pipeline (Day 4–7)
- [ ] Parse git diff: changed files → affected code chunks
- [ ] Filter for meaningful changes (skip whitespace, comments, tests)
- [ ] Query code-to-docs graph for affected doc sections
- [ ] LLM verification: is this doc section still accurate given the code change?

### Phase 3: Doc Repair Engine (Day 7–10)
- [ ] Generate targeted corrections preserving original style/structure
- [ ] Second LLM validation pass (quality gate)
- [ ] Correction modes: auto-fix (high confidence) vs. draft with TODOs (low confidence)

### Phase 4: GitHub Action (Day 10–12)
- [ ] Dockerfile + action.yml with inputs/outputs/triggers
- [ ] PR workflow: create branch + PR for high-confidence fixes
- [ ] PR comment for low-confidence flags with section links

### Phase 5: Test on Real Repo (Day 12–13)
- [ ] Fork FastAPI or Pydantic, install Action, make deliberate breaking changes
- [ ] Measure: true positives, false positives, false negatives, correction quality

### Phase 6: Polish (Day 13–14)
- [ ] Publish to GitHub Actions Marketplace
- [ ] Demo recording under 3 minutes

## APIs Needed
| API | Purpose | Free Tier? |
|-----|---------|-----------|
| OpenAI text-embedding-3-small | Embedding code + doc sections | $0.02/1M tokens |
| OpenAI GPT-4o / Anthropic Claude Sonnet | Doc repair + staleness check | $5 credit |
| GitHub API (PyGithub) | Create PRs, post comments | Free |
| ChromaDB | Vector store (file-based) | Free OSS |

## How to Test
```bash
# Install on your repo via GitHub Actions
# Make a code change that breaks a doc
git commit -m "rename parameter foo to bar"
git push origin feature-branch
# Action auto-runs, posts PR comment with stale doc sections
```

## How to Deploy
1. Add to repo: `.github/workflows/doc-check.yml`
2. Set secret: `OPENAI_API_KEY`
3. Optionally publish to Actions Marketplace for others to install

## Portfolio Talking Point
"I shipped a GitHub Action (installable from the Marketplace) that catches stale docs on every PR — solving the universal pain point that every developer has experienced."
