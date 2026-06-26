# Self-Healing Docs — Automated Documentation Staleness Detection

> Detect when code changes make documentation stale, generate corrected doc sections with GPT-4o, and post findings directly to GitHub pull requests.

---

## Architecture

```
 Pull Request (code changes)
          │
          ▼
┌─────────────────────────────────────────────────────┐
│  GitHub Action  (.github/workflows/doc-check.yml)   │
│                                                      │
│  python src/main.py --repo . --pr <PR_NUMBER>        │
└─────────────────────┬───────────────────────────────┘
                      │
          ┌───────────┴───────────┐
          │                       │
          ▼                       ▼
  ┌──────────────┐       ┌───────────────┐
  │  parser.py   │       │ detector.py   │
  │              │       │               │
  │ parse_python │       │ scan_repo()   │
  │ parse_md     │       │ check_        │
  │ CodeChunk    │       │ staleness()   │
  │ DocSection   │       └───────┬───────┘
  └──────┬───────┘               │
         │ chunks / sections      │ stale items
         └──────────┬────────────┘
                    │
                    ▼
          ┌─────────────────┐
          │  doc_checker.py │
          │                 │
          │ check_file_     │◄── text-embedding-3-small
          │ staleness()     │    (cosine similarity)
          │                 │
          │ StalenessResult │◄── GPT-4o (update gen)
          └────────┬────────┘
                   │
          ┌────────┴────────┐
          │                 │
          ▼                 ▼
  ┌──────────────┐  ┌──────────────────┐
  │  rewriter.py │  │github_commenter  │
  │  repair_     │  │.py               │
  │  section()   │  │post_pr_comment() │
  │  apply_fix() │  │(PyGithub)        │
  └──────────────┘  └──────────────────┘
                           │
                           ▼
                    PR Comment (table of
                    stale files + diffs)
```

---

## How the GitHub Action Works

1. Triggers on any PR that changes `*.py` files
2. Checks out the repo with `fetch-depth: 2` to see the diff
3. Runs `python src/main.py --repo . --pr <number>` with `OPENAI_API_KEY` injected from GitHub Secrets
4. `doc_checker.py` embeds each code/doc pair and computes cosine similarity
5. Pairs below `STALENESS_THRESHOLD` (default 0.75) are flagged as stale
6. GPT-4o generates a corrected doc section for each stale pair
7. `github_commenter.py` posts a structured Markdown table to the PR as a comment

---

## Features

- **Embedding-based staleness detection** (`doc_checker.py`) — uses `text-embedding-3-small` to compare code and documentation semantically; no brittle keyword matching
- **Configurable threshold** — set `STALENESS_THRESHOLD` env var (default `0.75`); lower values are more permissive
- **GPT-4o update generation** — when a pair is stale, GPT-4o rewrites only the outdated section while preserving tone and structure
- **GitHub PR integration** (`github_commenter.py`) — posts a formatted Markdown table with similarity scores and collapsible suggested updates for each stale file
- **CLI entrypoint** (`main.py`) — `--check-only` mode for local development, `--pr N` mode for CI, `--no-fix` for fast scans without GPT-4o calls
- **Legacy LLM-based checker** (`detector.py`) — prompt-based staleness check as a fallback or complement to the embedding approach
- **Auto-repair** (`rewriter.py`) — `apply_fix()` writes corrected content back to the doc file in place

---

## Setup

```bash
# 1. Enter the project directory
cd 04-self-healing-docs

# 2. Create a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt
pip install PyGithub              # only needed for GitHub PR comments

# 4. Configure environment
cp .env.example .env
# Edit .env:
#   OPENAI_API_KEY=sk-...
#   GITHUB_TOKEN=ghp-...          (only needed for --pr mode)
#   GITHUB_REPO=owner/repo        (only needed for --pr mode)
#   STALENESS_THRESHOLD=0.75      (optional, default 0.75)
```

---

## Running

### Local check-only (no GitHub post)

```bash
python src/main.py --repo . --check-only
```

Scans `sample_code/` against `sample_docs/`, prints staleness results and suggested updates to stdout. No API calls to GitHub.

### Fast scan (skip GPT-4o update generation)

```bash
python src/main.py --repo . --check-only --no-fix
```

Only calls the embedding API — much faster and cheaper. Good for a quick health check.

### Custom directories

```bash
python src/main.py --repo /path/to/project \
    --code-dir src \
    --docs-dir docs \
    --check-only
```

### Post findings to a GitHub PR

```bash
export GITHUB_TOKEN=ghp-...
export GITHUB_REPO=owner/myrepo

python src/main.py --repo . --pr 42
```

### Run legacy detector (prompt-based)

```bash
python src/detector.py
```

### Auto-repair a stale section in place

```python
from src.rewriter import apply_fix

apply_fix({
    "doc_file": "sample_docs/api_reference.md",
    "section": "Authentication",
    "code_ref": "authenticate",
    "reason": "New OAuth2 flow not mentioned",
})
```

---

## Testing

```bash
# Smoke test — embedding similarity only, no GPT-4o
python src/main.py --repo . --check-only --no-fix

# Parser unit test (no API key needed)
python - << 'EOF'
import sys; sys.path.insert(0, "src")
from parser import parse_python_file, parse_markdown_file

chunks = parse_python_file("sample_code/api.py")
sections = parse_markdown_file("sample_docs/api_reference.md")
print(f"Code chunks: {[c.name for c in chunks]}")
print(f"Doc sections: {[s.heading for s in sections]}")
EOF

# Full integration test (requires OPENAI_API_KEY)
python src/main.py --repo . --check-only
```

---

## Deploying as a GitHub Action

The workflow file is already at `.github/workflows/doc-check.yml`.

### Required GitHub Secrets

Go to `Settings → Secrets and variables → Actions` and add:

| Secret | Value |
|--------|-------|
| `OPENAI_API_KEY` | Your OpenAI API key |
| `GITHUB_TOKEN` | Automatically provided by Actions — no manual setup needed |

The workflow triggers on pull requests that touch any `*.py` file. To change the trigger or target paths, edit `.github/workflows/doc-check.yml`.

### Deploying with Docker (standalone scanner)

```bash
docker build -t self-healing-docs .
docker run --env-file .env self-healing-docs \
    python src/main.py --repo . --check-only
```

---

## APIs and Secrets

| Service | Purpose | Model / Cost | Required? |
|---------|---------|--------------|-----------|
| OpenAI Embeddings | Staleness detection | text-embedding-3-small (~$0.02/1M tokens) | Yes |
| OpenAI Chat | Update generation | gpt-4o (~$5/1M output tokens) | Only with `--no-fix` omitted |
| OpenAI Chat | Staleness explanation | gpt-4o-mini (~$0.60/1M output tokens) | Only with `--no-fix` omitted |
| GitHub API | PR comment posting | Free (rate-limited) | Only for `--pr` mode |

Set in `.env`:
```
OPENAI_API_KEY=sk-...
GITHUB_TOKEN=ghp-...
GITHUB_REPO=owner/repo
STALENESS_THRESHOLD=0.75
```

---

## Project Structure

```
04-self-healing-docs/
├── .github/
│   └── workflows/
│       └── doc-check.yml         # GitHub Actions CI trigger
├── src/
│   ├── doc_checker.py            # Embedding similarity + GPT-4o update gen
│   ├── github_commenter.py       # Post structured PR comment via PyGithub
│   ├── main.py                   # CLI: --check-only / --pr modes
│   ├── detector.py               # Legacy: prompt-based staleness checker
│   ├── parser.py                 # Parse Python files and Markdown sections
│   ├── rewriter.py               # In-place doc section repair
│   └── __init__.py
├── sample_code/
│   └── api.py                    # Example source file
├── sample_docs/
│   └── api_reference.md          # Example documentation
├── requirements.txt
├── Dockerfile
└── .env.example
```
