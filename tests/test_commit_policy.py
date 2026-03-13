from __future__ import annotations

import unittest

from scripts import CheckResult, Finding, RepoConfig
from scripts.apply_fixes import choose_commit_message, commit_prefix_for_priority, should_commit


class CommitPolicyTests(unittest.TestCase):
    def test_commit_prefix_mapping(self) -> None:
        self.assertEqual(commit_prefix_for_priority("P1"), "fix")
        self.assertEqual(commit_prefix_for_priority("P2"), "perf")
        self.assertEqual(commit_prefix_for_priority("P3"), "docs")
        self.assertEqual(commit_prefix_for_priority("P4"), "chore")

    def test_choose_commit_message_uses_highest_priority(self) -> None:
        findings = [Finding(priority="P3", title="Docs", details="Missing README", source="test")]
        message = choose_commit_message("InboxIQ", findings)
        self.assertTrue(message.startswith("docs:"))

    def test_should_commit_blocks_failed_checks(self) -> None:
        config = RepoConfig(name="InboxIQ", path="C:/tmp", allow_auto_commit=True)
        allowed, reason = should_commit(True, config, [CheckResult(name="pytest", status="failed", summary="bad")])
        self.assertFalse(allowed)
        self.assertIn("checks failed", reason)


if __name__ == "__main__":
    unittest.main()
