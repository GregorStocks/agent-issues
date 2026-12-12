"""Claim one or more issues using the shared local claim store."""

import sys
from pathlib import Path

from agent_issues.cli.common import default_branch
from agent_issues.issue_files import issue_path, issue_stem, load_issue
from agent_issues.local_claims import (
    ClaimConflictError,
    canonical_issue_key,
    claim_exact_keys,
    current_owner_claims,
    current_worktree_context,
    list_claims,
    resolve_issue_stem_for_key,
)

ISSUES_DIR = Path("issues")
ISSUE_NAMESPACE = "issues"


def list_claimed() -> list[str]:
    return sorted(record.key for record in list_claims(ISSUE_NAMESPACE))


def current_claimed_issue_stems() -> list[str]:
    stems = []
    for record in current_owner_claims(ISSUE_NAMESPACE):
        resolved = resolve_issue_stem_for_key(ISSUES_DIR, record.key)
        assert resolved is not None, (
            f"Current issue claim {record.key!r} does not resolve to an issue file"
        )
        stems.append(resolved)
    return sorted(stems)


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: issue-claim <issue-filename> [<issue-filename> ...]", file=sys.stderr)
        print("       issue-claim --current", file=sys.stderr)
        print("       issue-claim --list", file=sys.stderr)
        sys.exit(2)

    if sys.argv[1] in ("--list", "--current") and len(sys.argv) != 2:
        print(f"Error: {sys.argv[1]} takes no arguments", file=sys.stderr)
        sys.exit(2)

    if sys.argv[1] == "--list":
        for name in list_claimed():
            print(name)
        return

    if sys.argv[1] == "--current":
        current = current_claimed_issue_stems()
        if not current:
            sys.exit(1)
        for stem in current:
            print(stem)
        return

    issues = list(dict.fromkeys(issue_stem(arg) for arg in sys.argv[1:]))
    for issue in issues:
        path = issue_path(ISSUES_DIR, issue)
        if not path.exists():
            print(f"Error: {path} not found", file=sys.stderr)
            sys.exit(2)

    context = current_worktree_context()
    default = default_branch()
    if context.branch == default:
        print(
            f"Error: can't claim an issue from {default} — switch to a feature branch first",
            file=sys.stderr,
        )
        sys.exit(2)

    keys = [canonical_issue_key(issue) for issue in issues]
    metadata = {
        canonical_issue_key(issue): {
            "issue_stem_at_claim": issue,
            "issue_title": load_issue(issue_path(ISSUES_DIR, issue))["title"],
        }
        for issue in issues
    }
    try:
        claim_exact_keys(ISSUE_NAMESPACE, keys, metadata_by_key=metadata)
    except ClaimConflictError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)

    for issue in issues:
        print(f"Claimed {issue}")
    print(f"Branch: {context.branch}")
