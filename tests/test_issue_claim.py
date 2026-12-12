"""Tests for agent_issues.cli.issue_claim."""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from agent_issues.cli import issue_claim
from agent_issues.json5_utils import dumps_json5
from agent_issues.local_claims import ClaimConflictError, ClaimRecord


def _claim_record(key: str) -> ClaimRecord:
    return ClaimRecord(
        namespace="issues",
        key=key,
        claim_path=Path(f"/tmp/{key}.json"),
        worktree_path=Path("/tmp/wt"),
        worktree_name="wt",
        branch="feature",
        payload={"key": key},
    )


def _issues_dir(tmp_path: Path) -> Path:
    issues_dir = tmp_path / "issues"
    issues_dir.mkdir()
    (issues_dir / "p1-first.json5").write_text(dumps_json5({"title": "First", "priority": 1}))
    (issues_dir / "p2-second.json5").write_text(dumps_json5({"title": "Second", "priority": 2}))
    issue_claim.ISSUES_DIR = issues_dir
    return issues_dir


def test_claims_several_issues_in_one_call(tmp_path: Path, capsys) -> None:
    _issues_dir(tmp_path)

    with (
        patch.object(sys, "argv", ["issue-claim", "p1-first", "p2-second.json5"]),
        patch.object(issue_claim, "default_branch", return_value="main"),
        patch.object(
            issue_claim,
            "current_worktree_context",
            return_value=MagicMock(branch="feature"),
        ),
        patch.object(issue_claim, "claim_exact_keys") as mock_claim,
    ):
        issue_claim.main()

    assert mock_claim.call_args.args == ("issues", ["first", "second"])
    assert capsys.readouterr().out == "Claimed p1-first\nClaimed p2-second\nBranch: feature\n"


def test_missing_issue_claims_nothing(tmp_path: Path) -> None:
    _issues_dir(tmp_path)

    with (
        patch.object(sys, "argv", ["issue-claim", "p1-first", "p3-missing"]),
        patch.object(issue_claim, "claim_exact_keys") as mock_claim,
        pytest.raises(SystemExit, match="2"),
    ):
        issue_claim.main()

    mock_claim.assert_not_called()


def test_conflict_exits_1(tmp_path: Path) -> None:
    _issues_dir(tmp_path)

    with (
        patch.object(sys, "argv", ["issue-claim", "p1-first"]),
        patch.object(issue_claim, "default_branch", return_value="main"),
        patch.object(
            issue_claim,
            "current_worktree_context",
            return_value=MagicMock(branch="feature"),
        ),
        patch.object(issue_claim, "claim_exact_keys", side_effect=ClaimConflictError("taken")),
        pytest.raises(SystemExit, match="1"),
    ):
        issue_claim.main()


def test_refuses_default_branch(tmp_path: Path) -> None:
    _issues_dir(tmp_path)

    with (
        patch.object(sys, "argv", ["issue-claim", "p1-first"]),
        patch.object(issue_claim, "default_branch", return_value="main"),
        patch.object(
            issue_claim,
            "current_worktree_context",
            return_value=MagicMock(branch="main"),
        ),
        patch.object(issue_claim, "claim_exact_keys") as mock_claim,
        pytest.raises(SystemExit, match="2"),
    ):
        issue_claim.main()

    mock_claim.assert_not_called()


def test_current_lists_every_claim(tmp_path: Path, capsys) -> None:
    _issues_dir(tmp_path)

    with (
        patch.object(sys, "argv", ["issue-claim", "--current"]),
        patch.object(
            issue_claim,
            "current_owner_claims",
            return_value=[_claim_record("second"), _claim_record("first")],
        ),
    ):
        issue_claim.main()

    assert capsys.readouterr().out == "p1-first\np2-second\n"


def test_current_exits_1_without_claims(tmp_path: Path) -> None:
    _issues_dir(tmp_path)

    with (
        patch.object(sys, "argv", ["issue-claim", "--current"]),
        patch.object(issue_claim, "current_owner_claims", return_value=[]),
        pytest.raises(SystemExit, match="1"),
    ):
        issue_claim.main()
