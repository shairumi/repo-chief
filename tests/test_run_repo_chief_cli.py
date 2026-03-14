from __future__ import annotations

import io
import unittest
from argparse import Namespace
from contextlib import redirect_stderr
from unittest.mock import patch

from scripts import RepoConfig
from scripts import run_repo_chief


class RunRepoChiefCliTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
