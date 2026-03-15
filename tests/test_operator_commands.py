from __future__ import annotations

import json
import shutil
import subprocess
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from scripts import CheckResult, FixAction, RepoReport, utc_now_iso
from scripts.approval_state import create_pending_approval, get_pending_approval, load_state
from scripts.operator_commands import OperatorCommandBridge


def _temp_dir(prefix: str) -> Path:
    root = Path(__file__).resolve().parents[1] / ".tmp-tests"
    root.mkdir(exist_ok=True)
    target = root / f"{prefix}-{uuid.uuid4().hex}"
    target.mkdir()
    return target


def _write_repos_config(base_dir: Path, repo_path: Path) -> None:
    payload = {
        "repos": [
            {
                "name": "PlayRank",
                "path": str(repo_path),
                "default_branch": "master",
                "ecosystem": "python",
                "checks": ["syntax"],
                "docs_expected": ["README.md"],
                "allow_auto_fix": True,
                "allow_auto_commit": True,
                "maintenance_branch": "repo-chief-maintenance",
                "priority": 1,
                "notes": "test repo",
            }
        ]
    }
    (base_dir / "repos.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _init_git_repo(root: Path) -> None:
    subprocess.run(["git", "init", "."], cwd=root, check=True, capture_output=True, text=True)
    subprocess.run(["git", "config", "user.name", "Repo Chief Tests"], cwd=root, check=True, capture_output=True, text=True)
    subprocess.run(["git", "config", "user.email", "tests@example.com"], cwd=root, check=True, capture_output=True, text=True)
    (root / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=root, check=True, capture_output=True, text=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=root, check=True, capture_output=True, text=True)


def _build_report(*, repo_name: str = "PlayRank", cleanup_paths: list[tuple[str, bool]] | None = None) -> RepoReport:
    report = RepoReport(
        mode="live",
        repo_name=repo_name,
        repo_path="C:/tmp/playrank",
        default_branch="master",
        ecosystem="python",
        timestamp=utc_now_iso(),
        accessible=True,
        checks=[CheckResult(name="syntax", status="passed", summary="ok")],
        fixes=[
            FixAction(
                category="docs",
                description="Proposed documentation/config improvements",
                files_changed=["C:/tmp/playrank/README.md", "C:/tmp/playrank/.env.example"],
                commit_prefix="docs",
                applied=False,
            )
        ],
    )
    if cleanup_paths:
        from scripts import CleanupProposal

        report.cleanup_proposals = [
            CleanupProposal(
                path=path,
                git_status="??",
                category="transient cache artifacts" if safe else "modified source files",
                risk="low" if safe else "high",
                recommended_action="cleanup",
                safe_to_clean=safe,
                gitignore_recommended=safe,
            )
            for path, safe in cleanup_paths
        ]
    return report


class OperatorCommandTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base_dir = _temp_dir("operator")
        self.outputs_dir = self.base_dir / "outputs"
        self.outputs_dir.mkdir()
        self.repo_dir = self.base_dir / "PlayRank"
        self.repo_dir.mkdir()
        _init_git_repo(self.repo_dir)
        _write_repos_config(self.base_dir, self.repo_dir)
        self.approvals_path = self.outputs_dir / "pending-approvals.json"
        self.runner = Mock()
        self.bridge = OperatorCommandBridge(
            base_dir=self.base_dir,
            approvals_path=self.approvals_path,
            runner=self.runner,
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.base_dir, ignore_errors=True)

    def test_parse_command_supports_repo_argument(self) -> None:
        parsed = self.bridge.parse_command("/dryrun PlayRank")
        self.assertEqual(parsed, {"command": "/dryrun", "repo": "PlayRank"})

    def test_parse_command_supports_new_self_improvement_commands(self) -> None:
        self.assertEqual(self.bridge.parse_command("/scorecard"), {"command": "/scorecard", "repo": None})
        self.assertEqual(self.bridge.parse_command("/feedback PlayRank"), {"command": "/feedback", "repo": "PlayRank"})

    def test_unknown_command_falls_back_safely(self) -> None:
        result = self.bridge.handle_message("/unknown")
        self.assertFalse(result["handled"])
        self.assertEqual(result["response"], "")

    def test_live_creates_pending_approval_without_executing(self) -> None:
        with patch("scripts.operator_commands.assess_live_readiness", return_value=(_build_report(), True)):
            response = self.bridge.handle_message("/live PlayRank")
        approval = get_pending_approval(self.approvals_path, "PlayRank", "live")
        self.assertIn("Live Run Proposal: PlayRank", response["response"])
        self.assertIsNotNone(approval)
        self.runner.assert_not_called()

    def test_approve_live_requires_pending_approval(self) -> None:
        response = self.bridge.handle_message("/approve_live PlayRank")
        self.assertEqual(
            response["response"],
            "No pending live approval found for PlayRank. Run /live PlayRank first.",
        )
        self.runner.assert_not_called()

    def test_approve_live_executes_only_with_valid_pending_approval(self) -> None:
        create_pending_approval(
            self.approvals_path,
            repo_name="PlayRank",
            approval_type="live",
            summary="proposal",
            expires_at="2099-01-01T00:00:00+00:00",
        )
        summary = SimpleNamespace(
            mode="live",
            repos_scanned=["PlayRank"],
            checks_passed=1,
            checks_failed=0,
            project_suggestions_count=1,
            commits_made=[],
        )
        report = _build_report()
        paths = {"summary_markdown": str(self.outputs_dir / "latest-summary.md")}
        self.runner.return_value = (summary, [report], paths)

        with patch("scripts.operator_commands.assess_live_readiness", return_value=(_build_report(), True)):
            response = self.bridge.handle_message("/approve_live PlayRank")

        state = load_state(self.approvals_path)
        self.assertIn("Repo-Chief Live Run Complete", response["response"])
        self.assertEqual(state["approvals"][-1]["status"], "executed")
        self.runner.assert_called_once()

    def test_approve_cleanup_respects_safe_cleanup_rules(self) -> None:
        cache_dir = self.repo_dir / "__pycache__"
        cache_dir.mkdir()
        (cache_dir / "demo.cpython-312.pyc").write_bytes(b"pyc")
        create_pending_approval(
            self.approvals_path,
            repo_name="PlayRank",
            approval_type="cleanup",
            summary="cleanup proposal",
            expires_at="2099-01-01T00:00:00+00:00",
        )

        response = self.bridge.handle_message("/approve_cleanup PlayRank")

        self.assertIn("Cleanup Executed: PlayRank", response["response"])
        self.assertFalse(cache_dir.exists())
        state = load_state(self.approvals_path)
        self.assertEqual(state["approvals"][-1]["status"], "executed")

    def test_cancel_clears_pending_approval_state(self) -> None:
        create_pending_approval(
            self.approvals_path,
            repo_name="PlayRank",
            approval_type="live",
            summary="proposal",
            expires_at="2099-01-01T00:00:00+00:00",
        )

        response = self.bridge.handle_message("/cancel")

        self.assertEqual(response["response"], "Cancelled 1 pending approval(s).")
        self.assertEqual(load_state(self.approvals_path)["approvals"][-1]["status"], "cancelled")

    def test_formatting_is_concise_and_includes_file_paths(self) -> None:
        summary = SimpleNamespace(
            mode="dry-run",
            repos_scanned=["PlayRank"],
            checks_passed=5,
            checks_failed=0,
            project_suggestions_count=2,
            commits_made=[],
        )
        report = _build_report()
        report.mode = "dry-run"
        report.docs_created_or_updated = []
        path = self.outputs_dir / "latest-summary.md"
        response = self.bridge.format_run_result(
            summary,
            [report],
            {"summary_markdown": str(path)},
        )
        self.assertIn("Repo-Chief Dry-Run Complete", response)
        self.assertIn("Files:", response)
        self.assertIn("latest-summary.md", response)
        self.assertLess(len(response), 500)

    def test_pending_approval_json_expires_stale_records(self) -> None:
        create_pending_approval(
            self.approvals_path,
            repo_name="PlayRank",
            approval_type="live",
            summary="proposal",
            expires_at="2000-01-01T00:00:00+00:00",
        )
        state = load_state(self.approvals_path, now_iso="2099-01-01T00:00:00+00:00")
        self.assertEqual(state["approvals"][-1]["status"], "cancelled")

    def test_feedback_command_returns_template_path(self) -> None:
        response = self.bridge.handle_message("/feedback PlayRank")
        self.assertIn("operator-feedback.jsonl", response["response"])
        self.assertIn('"repo": "PlayRank"', response["response"])


if __name__ == "__main__":
    unittest.main()
