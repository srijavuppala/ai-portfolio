"""
GitHub PR integration — posts a structured staleness report as a PR comment.

Requirements:
    pip install PyGithub

Environment variables:
    GITHUB_TOKEN   : Personal access token or Actions-injected token
    GITHUB_REPO    : Owner/repo string, e.g. "acme/myrepo"
"""
import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv

load_dotenv()


# ---------------------------------------------------------------------------
# Data model (mirrors doc_checker.StalenessResult but avoids circular import)
# ---------------------------------------------------------------------------

@dataclass
class Finding:
    file: str
    doc_path: str
    similarity_score: float
    is_stale: bool
    stale_reason: Optional[str] = None
    suggested_update: Optional[str] = None


# ---------------------------------------------------------------------------
# Comment formatting
# ---------------------------------------------------------------------------

def _build_comment(findings: list[Finding]) -> str:
    """
    Render a Markdown table summarising stale findings for a PR comment.
    """
    stale = [f for f in findings if f.is_stale]
    clean = [f for f in findings if not f.is_stale]

    lines: list[str] = ["## Doc Staleness Report", ""]

    if not stale:
        lines.append("All checked documentation is up to date with the code changes in this PR.")
        if clean:
            lines += [
                "",
                f"**{len(clean)} file(s) checked — all healthy.**",
            ]
        return "\n".join(lines)

    lines += [
        f"**{len(stale)} stale doc section(s) detected** across {len(findings)} file pair(s) checked.",
        "",
        "| Source File | Documentation | Similarity | Reason |",
        "|-------------|--------------|-----------|--------|",
    ]
    for f in stale:
        reason = (f.stale_reason or "—").replace("|", "\\|").replace("\n", " ")
        lines.append(
            f"| `{f.file}` | `{f.doc_path}` "
            f"| {f.similarity_score:.3f} | {reason} |"
        )

    if any(f.suggested_update for f in stale):
        lines += ["", "### Suggested Updates", ""]
        for f in stale:
            if f.suggested_update:
                lines += [
                    f"<details><summary><code>{f.doc_path}</code></summary>",
                    "",
                    "```markdown",
                    f.suggested_update[:2000],
                    "```",
                    "",
                    "</details>",
                    "",
                ]

    if clean:
        lines += [
            "",
            f"<details><summary>{len(clean)} file(s) passed the staleness check</summary>",
            "",
        ]
        for f in clean:
            lines.append(f"- `{f.file}` → `{f.doc_path}` (score: {f.similarity_score:.3f})")
        lines += ["", "</details>"]

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# GitHub API
# ---------------------------------------------------------------------------

def post_pr_comment(
    pr_number: int,
    findings: list[Finding],
    repo: Optional[str] = None,
    token: Optional[str] = None,
) -> str:
    """
    Post a structured comment listing stale docs to a GitHub pull request.

    Parameters
    ----------
    pr_number : The pull-request number.
    findings  : List of Finding objects (from doc_checker or converted manually).
    repo      : "owner/repo" string. Falls back to GITHUB_REPO env var.
    token     : GitHub PAT or Actions token. Falls back to GITHUB_TOKEN env var.

    Returns
    -------
    URL of the posted comment.
    """
    try:
        from github import Github
    except ImportError as exc:
        raise ImportError(
            "PyGithub is required: pip install PyGithub"
        ) from exc

    _token = token or os.getenv("GITHUB_TOKEN")
    _repo  = repo  or os.getenv("GITHUB_REPO")

    if not _token:
        raise ValueError("GITHUB_TOKEN is not set.")
    if not _repo:
        raise ValueError("GITHUB_REPO is not set (e.g. 'owner/repo').")

    gh         = Github(_token)
    repository = gh.get_repo(_repo)
    pr         = repository.get_pull(pr_number)
    body       = _build_comment(findings)
    comment    = pr.create_issue_comment(body)
    return comment.html_url


def findings_from_staleness_results(results: list) -> list[Finding]:
    """
    Convert a list of doc_checker.StalenessResult objects into Finding objects
    so github_commenter has no hard dependency on doc_checker's dataclass.
    """
    return [
        Finding(
            file=r.file,
            doc_path=r.doc_path,
            similarity_score=r.similarity_score,
            is_stale=r.is_stale,
            stale_reason=r.stale_reason,
            suggested_update=r.suggested_update,
        )
        for r in results
    ]
