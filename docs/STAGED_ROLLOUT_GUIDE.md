# Staged Rollout Guide

## Phase 1: Configuration Only
1. Replace placeholder paths in `repos.local.json` or your private repo config file.
2. Leave `allow_auto_commit` set to `false` for every repository.
3. Run `python scripts/run_repo_chief.py --validate-config`.

## Phase 2: Single-Repo Dry-Run
1. Choose the highest-priority repository.
2. Run `python scripts/run_repo_chief.py --dry-run --repo <repo-name>`.
3. Review `outputs/repo-reports/<repo-name>.md` and `outputs/latest-summary.md`.

## Phase 3: Multi-Repo Dry-Run
1. Run `python scripts/run_repo_chief.py --dry-run --all`.
2. Confirm that reports, summaries, and Telegram notifications are stable.
3. Adjust checks or docs expectations where the results are noisy.

## Phase 4: Maintenance Branch Preparation
1. Ensure each candidate repository has a clean working tree.
2. Confirm the default branch name in your private repo config file.
3. Set `maintenance_branch` if a repo needs a non-default maintenance branch name.

## Phase 5: Limited Live Mode
1. Enable `allow_auto_commit` for one stable repository.
2. Run `python scripts/run_repo_chief.py --live --repo <repo-name>`.
3. Verify that Repo-Chief switched to `repo-chief-maintenance` and did not push anywhere.

## Phase 6: Scheduled Operation
1. Keep nightly automation on dry-run until multiple live runs are clean.
2. Promote only low-risk repositories to live mode.
3. Review large change set warnings manually before allowing human merge work.
