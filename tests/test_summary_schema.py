from __future__ import annotations

import json
import shutil
import unittest
import uuid
from pathlib import Path

from scripts import CheckResult, Finding, RepoReport, RunSummary, utc_now_iso
from scripts.summarize_results import build_summary, write_repo_report, write_summary_files


def _temp_dir() -> Path:
    root = Path(__file__).resolve().parents[1] / ".tmp-tests"
    root.mkdir(exist_ok=True)
    target = root / f"summary-{uuid.uuid4().hex}"
    target.mkdir()
    return target


class SummarySchemaTests(unittest.TestCase):
    def test_summary_json_contains_required_keys(self) -> None:
        summary = RunSummary(
            timestamp=utc_now_iso(),
            mode="dry-run",
            repos_scanned=["InboxIQ"],
            commits_made=[],
            checks_passed=3,
            checks_failed=1,
            docs_created_or_updated=["README.md"],
            project_suggestions_count=2,
            top_blockers=["pytest failed"],
            next_recommended_actions=["Fix failing tests"],
            telegram_status="skipped",
            repo_reports=[
                RepoReport(
                    mode="dry-run",
                    repo_name="InboxIQ",
                    repo_path="C:/tmp",
                    default_branch="main",
                    ecosystem="python",
                    timestamp=utc_now_iso(),
                    accessible=True,
                ).__dict__
            ],
        )
        temp_dir = _temp_dir()
        try:
            _, json_path = write_summary_files(summary, temp_dir)
            payload = json.loads(Path(json_path).read_text(encoding="utf-8"))
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
        required = {
            "timestamp",
            "mode",
            "repos_scanned",
            "commits_made",
            "checks_passed",
            "checks_failed",
            "proposed_docs_updates",
            "project_suggestions_count",
            "top_blockers",
            "next_recommended_actions",
            "telegram_status",
            "repo_reports",
        }
        self.assertTrue(required.issubset(payload.keys()))
        self.assertNotIn("docs_created_or_updated", payload)

    def test_dry_run_markdown_uses_proposal_language(self) -> None:
        report = RepoReport(
            mode="dry-run",
            repo_name="PlayRank",
            repo_path="C:/tmp/playrank",
            default_branch="main",
            ecosystem="python",
            timestamp=utc_now_iso(),
            accessible=True,
            docs_created_or_updated=["README.md"],
            fixes=[],
        )
        summary = RunSummary(
            timestamp=utc_now_iso(),
            mode="dry-run",
            repos_scanned=["PlayRank"],
            commits_made=[],
            checks_passed=0,
            checks_failed=1,
            docs_created_or_updated=["README.md"],
            project_suggestions_count=0,
            top_blockers=["pytest failed"],
            next_recommended_actions=["Fix pytest failures"],
            telegram_status="skipped",
            repo_reports=[
                {
                    "mode": "dry-run",
                    "repo_name": "PlayRank",
                    "fixes": [
                        {
                            "description": "Proposed documentation/config improvements",
                            "category": "docs",
                            "files_changed": ["C:/tmp/playrank/README.md"],
                            "applied": False,
                        }
                    ],
                    "project_ideas": [],
                }
            ],
        )
        temp_dir = _temp_dir()
        try:
            repo_report_path = write_repo_report(report, temp_dir)
            markdown_path, _ = write_summary_files(summary, temp_dir)
            repo_markdown = Path(repo_report_path).read_text(encoding="utf-8")
            summary_markdown = Path(markdown_path).read_text(encoding="utf-8")
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
        self.assertIn("## Proposed Fixes", repo_markdown)
        self.assertIn("## Proposed Docs Updates", repo_markdown)
        self.assertNotIn("## Applied Fixes", repo_markdown)
        self.assertIn("- Proposed docs updates: 1", summary_markdown)
        self.assertIn("## Proposed Fixes", summary_markdown)
        self.assertIn("## Proposed Docs Updates", summary_markdown)
        self.assertNotIn("## Docs Generated", summary_markdown)

    def test_build_summary_backfills_blockers_from_failed_checks(self) -> None:
        report = RepoReport(
            mode="dry-run",
            repo_name="PlayRank",
            repo_path="C:/tmp/playrank",
            default_branch="main",
            ecosystem="python",
            timestamp=utc_now_iso(),
            accessible=True,
            findings=[
                Finding(
                    priority="P3",
                    title="Missing README.md",
                    details="Expected documentation file is missing: README.md",
                    source="docs_expected",
                )
            ],
            checks=[
                CheckResult(
                    name="pytest",
                    status="failed",
                    summary="pytest command failed with exit code 1",
                )
            ],
            top_blockers=[],
        )
        summary = build_summary([report], "dry-run")
        self.assertEqual(summary.top_blockers, ["pytest command failed with exit code 1"])


if __name__ == "__main__":
    unittest.main()
