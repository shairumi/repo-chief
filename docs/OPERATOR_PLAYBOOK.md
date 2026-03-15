# Operator Playbook

## Run Dry-Run
Use dry-run first for every new repository:

```text
python scripts/run_repo_chief.py --dry-run --repo InboxIQ
```

For all configured repositories:

```text
python scripts/run_repo_chief.py --dry-run --all
```

## Run Live Mode
Live mode should only be used after configuration validation passes and the target repository is ready for maintenance-branch work:

```text
python scripts/run_repo_chief.py --live --repo InboxIQ
```

## Roll Back Local Commits
Repo-Chief never pushes automatically. To roll back the latest local Repo-Chief commit:

```text
git log --oneline
git revert <commit-sha>
```

If the maintenance branch has not been shared and you explicitly want to discard the latest Repo-Chief commit, use your normal local recovery process on that repository.

## Review Reports
1. Read per-repo reports in `outputs/repo-reports/`.
2. Read the aggregate summary in `outputs/latest-summary.md`.
3. Review project suggestions in `outputs/project-ideas/`.
4. Check `outputs/startup-report.md` after bootstrap runs.

## Onboard A New Repo
1. Add the repository to `repos.local.json` or your private repo config file.
2. Set the real path, ecosystem, expected docs, and priority.
3. Keep `allow_auto_commit` set to `false` initially.
4. Run `python scripts/run_repo_chief.py --validate-config`.
5. Run `python scripts/run_repo_chief.py --dry-run --repo <repo-name>`.
6. Enable live mode only after the output is stable.

## Disable Auto-Commit
Set `allow_auto_commit` to `false` in your private repo config file for the repository. Repo-Chief will still scan, report, and suggest changes, but it will not create local commits.
