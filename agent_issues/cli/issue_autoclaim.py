"""Claim an issue automatically, or one or more issues by explicit name."""

import subprocess
import sys
from pathlib import Path

from agent_issues.cli.common import default_branch
from agent_issues.issue_files import issue_path, issue_stem, iter_issue_files, load_issue
from agent_issues.local_claims import (
    ClaimConflictError,
    canonical_issue_key,
    claim_exact_keys,
    claim_first_available_keys,
    current_owner_claims,
    current_worktree_context,
    resolve_issue_stem_for_key,
)

ISSUES_DIR = Path("issues")
ISSUE_NAMESPACE = "issues"


def merge_default_branch() -> None:
    branch = default_branch()
    subprocess.run(["git", "fetch", "origin"], check=True)
    subprocess.run(["git", "merge", f"origin/{branch}", "--no-edit"], check=True)


def load_issues() -> list[tuple[str, int, str]]:
    assert ISSUES_DIR.is_dir(), f"Issues directory not found: {ISSUES_DIR}"
    issues = []
    for path in iter_issue_files(ISSUES_DIR):
        data = load_issue(path)
        if data.get("blocked"):
            continue
        issues.append((path.stem, data.get("priority", 999), data["title"]))
    issues.sort(key=lambda issue: (issue[1], issue[0]))
    return issues


def _claimed_issue_stem(key: str) -> str:
    return resolve_issue_stem_for_key(ISSUES_DIR, key) or key


def _existing_owner_issue_claims() -> list[str]:
    return sorted(record.key for record in current_owner_claims(ISSUE_NAMESPACE))


def _ensure_not_on_default_branch() -> None:
    context = current_worktree_context()
    default = default_branch()
    if context.branch != default:
        return
    print(
        f"Error: can't claim an issue from {default} — switch to a feature branch first",
        file=sys.stderr,
    )
    sys.exit(2)


def claim_specific(issue_names: list[str]) -> None:
    stems = list(dict.fromkeys(issue_stem(name) for name in issue_names))
    metadata = {}
    for stem in stems:
        path = issue_path(ISSUES_DIR, stem)
        assert path.exists(), f"Issue file not found: {path}"
        metadata[canonical_issue_key(stem)] = {
            "issue_stem_at_claim": stem,
            "issue_title": load_issue(path)["title"],
        }

    try:
        records = claim_exact_keys(
            ISSUE_NAMESPACE,
            list(metadata),
            metadata_by_key=metadata,
        )
    except ClaimConflictError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)

    for record in records:
        print(f"Claimed: {_claimed_issue_stem(record.key)}")


def main() -> None:
    merge_default_branch()
    _ensure_not_on_default_branch()

    if len(sys.argv) >= 2:
        claim_specific(sys.argv[1:])
        return

    existing_keys = _existing_owner_issue_claims()
    if existing_keys:
        existing = ", ".join(_claimed_issue_stem(key) for key in existing_keys)
        print(
            f"Error: worktree already claims {existing}; refusing to auto-claim another issue",
            file=sys.stderr,
        )
        sys.exit(2)

    issues = load_issues()
    candidate_keys = [canonical_issue_key(stem) for stem, _priority, _title in issues]
    metadata = {
        canonical_issue_key(stem): {
            "issue_stem_at_claim": stem,
            "issue_title": title,
            "issue_priority": priority,
        }
        for stem, priority, title in issues
    }
    records = claim_first_available_keys(
        ISSUE_NAMESPACE,
        candidate_keys,
        1,
        metadata_by_key=metadata,
    )
    if not records:
        print("No claimable issues available.", file=sys.stderr)
        sys.exit(1)

    print(f"Claimed: {_claimed_issue_stem(records[0].key)}")
