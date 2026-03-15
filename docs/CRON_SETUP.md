# Cron Setup

Repo-Chief is designed to be scheduled later by OpenClaw cron, but it does not depend on cron to function today.

## Recommended Schedules
- Nightly maintenance run:
  - dry-run during rollout
  - live mode only after repositories are validated
- Weekly project-ideas run:
  - optional
  - useful for broader portfolio planning when code changes are not desired

## Safe Rollout Sequence
1. Configure repositories in `repos.local.json` or a private repo config file.
2. Run nightly dry-run for all repositories.
3. Review markdown and JSON output for one week.
4. Enable `allow_auto_fix` for stable repositories.
5. Enable `allow_auto_commit` only after repeated clean runs.
6. Add a weekly ideas-focused run if desired.

## Recommended Initial Command
```powershell
python .\scripts\run_repo_chief.py --all --dry-run
```

## Later Live Command
```powershell
python .\scripts\run_repo_chief.py --all --live
```

## Notes
- Keep max repos per run bounded for predictable runtime.
- Prefer staggered rollout over enabling every repository at once.
- Telegram summaries make it easier to monitor scheduled outcomes without opening the workspace directly.
