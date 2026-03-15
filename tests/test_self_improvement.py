from __future__ import annotations

import json
import shutil
import unittest
import uuid
from pathlib import Path

from scripts import RepoReport, RunSummary, utc_now_iso
from scripts.improvement_state import (
    append_feedback_entry,
    derive_learning_and_changes,
    load_golden_repos,
    load_jsonl,
    load_scorecard,
    load_weekly_priorities,
    update_scorecard,
)
from scripts.summarize_results import write_summary_files


def _temp_dir(prefix: str) -> Path:
    root = Path(__file__).resolve().parents[1] / ".tmp-tests"
    root.mkdir(exist_ok=True)
    target = root / f"{prefix}-{uuid.uuid4().hex}"
    target.mkdir()
    return target


class SelfImprovementTests(unittest.TestCase):
    def setUp(self) -> None:
        self.base_dir = _temp_dir("improvement")

    def tearDown(self) -> None:
        shutil.rmtree(self.base_dir, ignore_errors=True)

    def test_feedback_entry_serialization_round_trips(self) -> None:
        path = self.base_dir / "operator-feedback.jsonl"
        append_feedback_entry(
            path,
            repo="PlayRank",
            run_mode="dry-run",
            what_was_useful="clear blocker summary",
            what_was_noisy="too many P4 ideas",
            what_was_missed="dirty worktree warning",
            rating=4,
            timestamp="2026-03-15T00:00:00+00:00",
        )
        rows = load_jsonl(path)
        self.assertEqual(rows[0]["repo"], "PlayRank")
        self.assertEqual(rows[0]["rating"], 4)

    def test_weekly_priority_loading_uses_local_json(self) -> None:
        path = self.base_dir / "weekly_priorities.json"
        path.write_text(
            json.dumps(
                {
                    "active_priorities": ["reliability", "docs"],
                    "notes": "Focus on operator trust first.",
                    "updated_at": "2026-03-15T00:00:00+00:00",
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        payload = load_weekly_priorities(path)
        self.assertEqual(payload["active_priorities"], ["reliability", "docs"])

    def test_scorecard_updates_local_counters(self) -> None:
        scorecard_path = self.base_dir / "scorecard.json"
        scorecard_md_path = self.base_dir / "scorecard.md"
        summary = RunSummary(
            timestamp=utc_now_iso(),
            mode="dry-run",
            repos_scanned=["PlayRank"],
            commits_made=[],
            checks_passed=2,
            checks_failed=0,
            docs_created_or_updated=[],
            project_suggestions_count=1,
            top_blockers=[],
            next_recommended_actions=[],
        )
        report = RepoReport(
            mode="dry-run",
            repo_name="PlayRank",
            repo_path="C:/tmp/playrank",
            default_branch="main",
            ecosystem="python",
            timestamp=utc_now_iso(),
            accessible=True,
        )
        update_scorecard(
            scorecard_path,
            scorecard_md_path,
            summary=summary,
            reports=[report],
            feedback_entries=[],
            postmortems=[],
            priorities={"active_priorities": ["reliability"]},
            blocked_live_run=False,
        )
        payload = load_scorecard(scorecard_path)
        self.assertEqual(payload["total_runs"], 1)
        self.assertEqual(payload["dry_runs"], 1)
        self.assertEqual(payload["runs_with_zero_manual_follow_up"], 1)

    def test_golden_repo_config_loading(self) -> None:
        path = self.base_dir / "golden_repos.json"
        path.write_text(json.dumps({"golden_repos": ["PlayRank", "AuraLCI"]}, indent=2), encoding="utf-8")
        repos = load_golden_repos(path)
        self.assertEqual(repos, ["PlayRank", "AuraLCI"])

    def test_summary_rendering_includes_learned_and_changed_only_when_present(self) -> None:
        summary = RunSummary(
            timestamp=utc_now_iso(),
            mode="dry-run",
            repos_scanned=["PlayRank"],
            commits_made=[],
            checks_passed=1,
            checks_failed=0,
            docs_created_or_updated=[],
            project_suggestions_count=0,
            top_blockers=[],
            next_recommended_actions=[],
            active_priorities=["noise reduction"],
            learned=["PlayRank: reduce noise around low-value P4 ideas"],
            changed=["Rule added: suppress repeated low-signal idea spam"],
        )
        temp_dir = self.base_dir / "summary"
        temp_dir.mkdir()
        markdown_path, _json_path = write_summary_files(summary, temp_dir)
        markdown = Path(markdown_path).read_text(encoding="utf-8")
        self.assertIn("## I Learned", markdown)
        self.assertIn("## I Changed", markdown)
        self.assertIn("noise reduction", markdown)

    def test_learning_derivation_uses_new_feedback_and_rule_changes(self) -> None:
        learned, changed = derive_learning_and_changes(
            scorecard={
                "meta": {
                    "last_feedback_timestamp": "2026-03-14T00:00:00+00:00",
                    "last_postmortem_timestamp": "2026-03-14T00:00:00+00:00",
                    "last_priorities_signature": "[]",
                }
            },
            feedback_entries=[
                {
                    "timestamp": "2026-03-15T00:00:00+00:00",
                    "repo": "PlayRank",
                    "what_was_useful": "",
                    "what_was_noisy": "low-value P4 ideas",
                    "what_was_missed": "",
                }
            ],
            postmortems=[
                {
                    "timestamp": "2026-03-15T01:00:00+00:00",
                    "rule_added": "require stronger idea evidence before P4 output",
                    "follow_up_action": "",
                }
            ],
            priorities={"active_priorities": ["noise reduction"]},
        )
        self.assertTrue(learned)
        self.assertTrue(changed)


if __name__ == "__main__":
    unittest.main()
