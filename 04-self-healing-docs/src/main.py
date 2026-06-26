"""
CLI entry point for the Self-Healing Docs system.

Usage:
    # Scan repo and post findings to a PR:
    python src/main.py --repo . --pr 42

    # Local check-only mode (no GitHub post):
    python src/main.py --repo . --check-only

    # Specify custom code/docs directories:
    python src/main.py --repo . --check-only --code-dir src --docs-dir docs
"""
import argparse
import sys
from pathlib import Path

# Ensure src/ is on the path when running as `python src/main.py`
sys.path.insert(0, str(Path(__file__).parent))


def _print_results(results: list) -> int:
    """Print a human-readable staleness report. Returns number of stale files."""
    stale_count = 0
    for r in results:
        status = "STALE" if r.is_stale else "OK"
        marker = "[STALE]" if r.is_stale else "[OK]   "
        print(
            f"{marker} {r.file} <-> {r.doc_path}  "
            f"(similarity: {r.similarity_score:.3f})"
        )
        if r.is_stale:
            stale_count += 1
            if r.stale_reason:
                print(f"         Reason: {r.stale_reason}")
            if r.suggested_update:
                print("         --- Suggested update (first 400 chars) ---")
                print(r.suggested_update[:400])
                print("         ...")
    return stale_count


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Self-Healing Docs — detect and fix stale documentation."
    )
    parser.add_argument(
        "--repo", default=".", help="Path to the repository root (default: current dir)"
    )
    parser.add_argument(
        "--pr", type=int, default=None,
        help="Pull-request number to post a comment to (requires GITHUB_TOKEN + GITHUB_REPO)."
    )
    parser.add_argument(
        "--check-only", action="store_true",
        help="Print findings locally without posting to GitHub."
    )
    parser.add_argument(
        "--code-dir", default="sample_code",
        help="Subdirectory containing source files (default: sample_code)."
    )
    parser.add_argument(
        "--docs-dir", default="sample_docs",
        help="Subdirectory containing documentation files (default: sample_docs)."
    )
    parser.add_argument(
        "--threshold", type=float, default=None,
        help="Override STALENESS_THRESHOLD (0.0–1.0). Lower = more permissive."
    )
    parser.add_argument(
        "--no-fix", action="store_true",
        help="Skip GPT-4o update generation (faster, check-only semantics)."
    )
    args = parser.parse_args()

    # Optional threshold override
    if args.threshold is not None:
        import os
        os.environ["STALENESS_THRESHOLD"] = str(args.threshold)

    repo_path = Path(args.repo).resolve()
    code_dir  = str(repo_path / args.code_dir)
    docs_dir  = str(repo_path / args.docs_dir)

    print(f"Scanning: code={code_dir}  docs={docs_dir}")
    print(f"Threshold: {float(__import__('os').getenv('STALENESS_THRESHOLD', '0.75')):.2f}")
    print()

    from doc_checker import check_directory
    generate_fix = not args.no_fix and not args.check_only

    results = check_directory(code_dir, docs_dir, generate_fix=generate_fix)

    if not results:
        print("No matched code/doc pairs found. Check --code-dir and --docs-dir paths.")
        sys.exit(0)

    stale_count = _print_results(results)
    print()
    print(f"Summary: {len(results)} pair(s) checked — {stale_count} stale, {len(results)-stale_count} healthy.")

    # GitHub PR comment
    if args.pr and not args.check_only:
        from github_commenter import findings_from_staleness_results, post_pr_comment
        findings = findings_from_staleness_results(results)
        print(f"\nPosting comment to PR #{args.pr}...")
        url = post_pr_comment(args.pr, findings)
        print(f"Comment posted: {url}")

    sys.exit(1 if stale_count else 0)


if __name__ == "__main__":
    main()
