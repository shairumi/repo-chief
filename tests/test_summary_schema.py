from __future__ import annotations

import json
import shutil
import unittest
import uuid
from pathlib import Path

from scripts import RepoReport, RunSummary, utc_now_iso
from scripts.summarize_results import write_summary_files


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
            repo_reports=[RepoReport(repo_name="InboxIQ", repo_path="C:/tmp", default_branch="main", ecosystem="python", timestamp=utc_now_iso(), accessible=True).__dict__],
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
            "docs_created_or_updated",
            "project_suggestions_count",
            "top_blockers",
            "next_recommended_actions",
            "telegram_status",
            "repo_reports",
        }
        self.assertTrue(required.issubset(payload.keys()))


if __name__ == "__main__":
    unittest.main()
