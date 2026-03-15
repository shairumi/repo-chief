from __future__ import annotations

import io
import subprocess
import shutil
import unittest
import uuid
from argparse import Namespace
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from scripts import RepoConfig
from scripts.preflight_cleanup import analyze_dirty_worktree
from scripts import run_repo_chief


class RunRepoChiefCliTests(unittest.TestCase):
    def _init_git_repo(self) -> Path:
        tmp_root = Path(__file__).resolve().parents[1] / ".tmp-tests"
        tmp_root.mkdir(parents=True, exist_ok=True)
        root = tmp_root / f"preflight-{uuid.uuid4().hex}"
        root.mkdir()
        subprocess.run(["git", "init", "."], cwd=root, check=True, capture_output=True, text=True)
        subprocess.run(["git", "config", "user.name", "Repo Chief Tests"], cwd=root, check=True, capture_output=True, text=True)
        subprocess.run(["git", "config", "user.email", "tests@example.com"], cwd=root, check=True, capture_output=True, text=True)
        (root / "README.md").write_text("# Demo\n", encoding="utf-8")
        subprocess.run(["git", "add", "README.md"], cwd=root, check=True, capture_output=True, text=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=root, check=True, capture_output=True, text=True)
        return root

    def test_repo_selection_is_case_insensitive(self) -> None:
        configs = [
            RepoConfig(name="PlayRank", path="C:/tmp/playrank"),
            RepoConfig(name="LocaliSense", path="C:/tmp/localisense"),
        ]
        matched = run_repo_chief._match_repo_configs(configs, "playrank")
        self.assertEqual([config.name for config in matched], ["PlayRank"])

    def test_main_exits_nonzero_when_repo_name_matches_nothing(self) -> None:
        args = Namespace(
            dry_run=True,
            live=False,
            repo="InboxIQ",
            all=False,
            max_repos=None,
            validate_config=False,
            approve_cleanup=False,
        )
        configs = [
            RepoConfig(name="PlayRank", path="C:/tmp/playrank"),
            RepoConfig(name="LocaliSense", path="C:/tmp/localisense"),
        ]
        stderr = io.StringIO()

        with (
            patch.object(run_repo_chief, "_load_env_file"),
            patch.object(run_repo_chief, "_ensure_output_dirs"),
            patch.object(run_repo_chief, "parse_args", return_value=args),
            patch.object(run_repo_chief, "load_repos", return_value=configs),
            patch.object(run_repo_chief, "send_summary") as send_summary,
            redirect_stderr(stderr),
        ):
            exit_code = run_repo_chief.main()

        self.assertEqual(exit_code, 1)
        self.assertEqual(
            stderr.getvalue().strip(),
            "No configured repository matched '--repo InboxIQ'. Available repos: PlayRank, LocaliSense",
        )
        send_summary.assert_not_called()

    def test_cleanup_transient_check_artifacts_removes_python_cache_files(self) -> None:
        root = Path(__file__).resolve().parents[1] / ".tmp-tests" / "bytecode-cleanup"
        cache_dir = root / "__pycache__"
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
            (cache_dir / "app.cpython-312.pyc").write_bytes(b"pyc")
            (root / "module.pyo").write_bytes(b"pyo")
            run_repo_chief._cleanup_transient_check_artifacts(root)
            self.assertFalse(cache_dir.exists())
            self.assertFalse((root / "module.pyo").exists())
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_analyze_dirty_repo_classifies_safe_cache_artifacts(self) -> None:
        root = self._init_git_repo()
        try:
            cache_dir = root / "__pycache__"
            cache_dir.mkdir()
            (cache_dir / "demo.cpython-312.pyc").write_bytes(b"pyc")
            proposals, patterns = analyze_dirty_worktree(root)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(len(proposals), 1)
        self.assertEqual(proposals[0].category, "transient cache artifacts")
        self.assertEqual(proposals[0].risk, "low")
        self.assertTrue(proposals[0].safe_to_clean)
        self.assertTrue(proposals[0].gitignore_recommended)
        self.assertEqual(patterns, ["__pycache__/"])

    def test_analyze_dirty_repo_classifies_ambiguous_modified_files(self) -> None:
        root = self._init_git_repo()
        try:
            (root / "README.md").write_text("# Demo\n\nchanged\n", encoding="utf-8")
            proposals, patterns = analyze_dirty_worktree(root)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(len(proposals), 1)
        self.assertEqual(proposals[0].category, "modified source files")
        self.assertEqual(proposals[0].risk, "high")
        self.assertFalse(proposals[0].safe_to_clean)
        self.assertEqual(patterns, [])

    def test_live_mode_approved_cleanup_executes_safe_actions(self) -> None:
        root = self._init_git_repo()
        try:
            cache_dir = root / "__pycache__"
            cache_dir.mkdir()
            (cache_dir / "demo.cpython-312.pyc").write_bytes(b"pyc")
            config = RepoConfig(
                name="DemoRepo",
                path=str(root),
                default_branch="master",
                ecosystem="python",
                checks=[],
                docs_expected=["README.md"],
                allow_auto_fix=False,
                allow_auto_commit=False,
            )
            setattr(config, "approve_cleanup", True)
            report = run_repo_chief.scan_single_repo(config)
            report.mode = "live"
            can_continue = run_repo_chief._handle_dirty_preflight(config, report, True, True)
            gitignore = root / ".gitignore"
            gitignore_text = gitignore.read_text(encoding="utf-8")
            cache_dir_exists = cache_dir.exists()
        finally:
            shutil.rmtree(root, ignore_errors=True)
        self.assertTrue(can_continue)
        self.assertFalse(cache_dir_exists)
        self.assertEqual(report.cleanup_proposals, [])
        self.assertIn("__pycache__/", gitignore_text)

    def test_live_mode_dirty_preflight_without_safe_cleanup_recommends_manual_review(self) -> None:
        root = self._init_git_repo()
        try:
            (root / "README.md").write_text("# Demo\n\nchanged\n", encoding="utf-8")
            config = RepoConfig(
                name="DemoRepo",
                path=str(root),
                default_branch="master",
                ecosystem="python",
                checks=[],
                docs_expected=["README.md"],
                allow_auto_fix=False,
                allow_auto_commit=False,
            )
            report = run_repo_chief.scan_single_repo(config)
            report.mode = "live"
            can_continue = run_repo_chief._handle_dirty_preflight(config, report, False, True)
        finally:
            shutil.rmtree(root, ignore_errors=True)

        self.assertFalse(can_continue)
        self.assertIn(
            "Repo-Chief cannot safely auto-clean this dirty state; manually review the modified or untracked source files before rerunning live mode.",
            report.next_actions,
        )
        self.assertNotIn(
            "Re-run live mode with --approve-cleanup to remove only the safe cleanup candidates.",
            report.next_actions,
        )


if __name__ == "__main__":
    unittest.main()
