#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<EOF
Usage: $0 [OPTIONS] [GITHUB_USERNAME]

Push each project in this portfolio to its own GitHub repository.

If no username is supplied, the script defaults to "srijavuppala".

OPTIONS:
  --base DIR           Base directory containing the project folders (default: script directory)
  --branch NAME        Branch name to push (default: main)
  --create             Create repos automatically using GitHub CLI if missing
  --dry-run            Print commands without executing them
  -h, --help           Show this help message

Example:
  $0 --create
  $0 --create github-user
EOF
  exit 1
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
BASE="$SCRIPT_DIR"
BRANCH="main"
DRY_RUN=false
AUTO_CREATE=false
GITHUB_USER=""
DEFAULT_GITHUB_USER="srijavuppala"

while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help)
      usage
      ;;
    --base)
      shift
      BASE="$1"
      ;;
    --branch)
      shift
      BRANCH="$1"
      ;;
    --create)
      AUTO_CREATE=true
      ;;
    --dry-run)
      DRY_RUN=true
      ;;
    --*)
      echo "Unknown option: $1"
      usage
      ;;
    *)
      if [ -z "$GITHUB_USER" ]; then
        GITHUB_USER="$1"
      else
        echo "Unexpected argument: $1"
        usage
      fi
      ;;
  esac
  shift
done

if [ -z "$GITHUB_USER" ]; then
  GITHUB_USER="$DEFAULT_GITHUB_USER"
fi

if [ "$AUTO_CREATE" = true ] && ! command -v gh >/dev/null 2>&1; then
  echo "❌ --create requires GitHub CLI (gh) to be installed and authenticated."
  exit 1
fi

if [ ! -d "$BASE" ]; then
  echo "❌ Base path not found: $BASE"
  exit 1
fi

run_cmd() {
  if [ "$DRY_RUN" = true ]; then
    echo "+ $*"
  else
    "$@"
  fi
}

GITIGNORE_CONTENT='.env
.env.local
__pycache__/
*.py[cod]
venv/
.venv/
*.db
*.db-shm
*.db-wal
chroma_db/
cache_vectors/
outputs/
checkpoints/
*.bin
*.safetensors
bm25_index.json
reports/
uploads/
*.log
.DS_Store
.vscode/
.idea/'

# Bash 3.2 compatible: use two parallel indexed arrays
FOLDERS=(
  "01-model-regression-detection"
  "02-llm-cost-autopilot"
  "03-failure-forensics"
  "04-self-healing-docs"
  "05-llm-output-arbitration"
  "06-rag-hybrid-search"
  "07-semantic-caching"
  "08-text-to-sql"
  "09-prompt-versioning-ab-test"
  "10-fine-tuning-lora"
  "11-llm-gateway"
  "12-ai-feature-flags"
  "13-eval-dataset-generator"
  "14-multimodal-doc-processor"
  "15-agent-orchestration"
)

REPOS=(
  "ai-01-model-regression-detection"
  "ai-02-llm-cost-autopilot"
  "ai-03-failure-forensics"
  "ai-04-self-healing-docs"
  "ai-05-llm-output-arbitration"
  "ai-06-rag-hybrid-search"
  "ai-07-semantic-caching"
  "ai-08-text-to-sql"
  "ai-09-prompt-ab-testing"
  "ai-10-lora-fine-tuning"
  "ai-11-llm-gateway"
  "ai-12-ai-feature-flags"
  "ai-13-eval-dataset-generator"
  "ai-14-multimodal-doc-processor"
  "ai-15-agent-orchestration"
)

TOTAL=${#FOLDERS[@]}

for i in $(seq 0 $(expr $TOTAL - 1)); do
  FOLDER="${FOLDERS[$i]}"
  REPO="${REPOS[$i]}"
  DIR="$BASE/$FOLDER"

  if [ ! -d "$DIR" ]; then
    echo "⚠️  Skipping $FOLDER — folder not found"
    continue
  fi

  echo
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
  echo "📁 $FOLDER → github.com/$GITHUB_USER/$REPO"
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

  run_cmd pushd "$DIR" >/dev/null

  if [ ! -f .gitignore ]; then
    if [ "$DRY_RUN" = true ]; then
      echo "+ writing .gitignore"
    else
      printf '%s\n' "$GITIGNORE_CONTENT" > .gitignore
    fi
  fi

  if [ ! -d .git ]; then
    run_cmd git init
    run_cmd git checkout -b "$BRANCH"
  else
    echo "ℹ️  Existing git repository detected in $FOLDER"
  fi

  run_cmd git config user.email "srijavuppala11@gmail.com"
  run_cmd git config user.name "Srija Vuppala"

  if ! git rev-parse --verify "$BRANCH" >/dev/null 2>&1; then
    run_cmd git checkout -b "$BRANCH"
  else
    run_cmd git checkout "$BRANCH"
  fi

  run_cmd git add .

  if git rev-parse --verify HEAD >/dev/null 2>&1; then
    if ! git diff --cached --quiet || ! git diff --quiet; then
      run_cmd git commit -m "feat: update $FOLDER"
    else
      echo "ℹ️  No changes to commit for $FOLDER"
    fi
  else
    run_cmd git commit -m "feat: initial commit — $FOLDER"
  fi

  REMOTE_URL="https://github.com/$GITHUB_USER/$REPO.git"

  if [ "$AUTO_CREATE" = true ]; then
    if ! command -v gh >/dev/null 2>&1; then
      echo "❌ GitHub CLI unavailable; cannot create repo."
      run_cmd popd >/dev/null
      continue
    fi
    if ! gh repo view "$GITHUB_USER/$REPO" >/dev/null 2>&1; then
      echo "ℹ️  Creating repo $GITHUB_USER/$REPO"
      run_cmd gh repo create "$GITHUB_USER/$REPO" --public --source=. --remote=origin --push
      run_cmd popd >/dev/null
      continue
    fi
  fi

  if git remote get-url origin >/dev/null 2>&1; then
    run_cmd git remote set-url origin "$REMOTE_URL"
  else
    run_cmd git remote add origin "$REMOTE_URL"
  fi

  if run_cmd git push -u origin "$BRANCH"; then
    echo "✅ Pushed: https://github.com/$GITHUB_USER/$REPO"
  else
    echo "❌ Failed to push $REPO — verify the GitHub repo exists and your credentials are valid"
  fi

  run_cmd popd >/dev/null
done

cat <<EOF

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Done! Check your repos at:
https://github.com/$GITHUB_USER?tab=repositories
EOF
