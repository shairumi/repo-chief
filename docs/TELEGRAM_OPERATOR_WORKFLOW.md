# Telegram Operator Workflow

## Goal
Run Repo-Chief like an operator console in Telegram: deterministic commands first, bounded maintenance second, and live commits only after explicit human approval.

## Control Panel
Repo-Chief uses a text-first control panel. Telegram buttons are not implemented in this repository.

Primary commands:
- `/help`
- `/status`
- `/repos`
- `/dryrun`
- `/dryrun PlayRank`
- `/summary`
- `/report PlayRank`
- `/ideas`
- `/idea PlayRank`
- `/feedback PlayRank`
- `/priorities`
- `/scorecard`
- `/golden`
- `/postmortem`
- `/preflight AuraLCI`
- `/live PlayRank`
- `/approve_live PlayRank`
- `/approve_cleanup AuraLCI`
- `/cancel`

## Command Behavior
- `/help`
  Returns the control panel and command list.
- `/status`
  Shows configured repo count, last run mode, latest summary path, and pending approvals.
- `/repos`
  Lists configured repositories with ecosystem, `allow_auto_fix`, and `allow_auto_commit`.
- `/dryrun`
  Runs dry-run across configured repositories.
- `/dryrun <repo>`
  Runs dry-run for one repository.
- `/report <repo>`
  Returns the latest repo report summary and file path.
- `/summary`
  Returns the latest aggregate summary and file path.
- `/ideas`
  Lists recent idea files with short excerpts.
- `/idea <repo>`
  Returns the latest idea summary for that repository.
- `/feedback <repo>`
  Returns the feedback template and log path.
- `/priorities`
  Shows the active weekly priorities.
- `/scorecard`
  Shows compact local improvement metrics.
- `/golden`
  Runs dry-run checks across the configured golden repo set.
- `/postmortem`
  Shows recent misses and added rules.
- `/preflight <repo>`
  Runs preflight cleanliness analysis and creates a cleanup approval only when safe cleanup candidates exist.
- `/approve_cleanup <repo>`
  Executes only the approved safe cleanup candidates from preflight.
- `/live <repo>`
  Never runs live mode immediately. It performs readiness assessment first.
- `/approve_live <repo>`
  Executes live mode only when a matching pending live approval still exists and readiness is still clean.
- `/cancel`
  Cancels all pending approvals in `outputs/pending-approvals.json`.

## Approval Flow
### Live
1. Send `/live PlayRank`.
2. Repo-Chief inspects readiness, expected files, commit prefix, and cleanup blockers.
3. If the repo is clean enough for live review, Repo-Chief writes a pending live approval to `outputs/pending-approvals.json`.
4. Repo-Chief replies with a concise proposal and tells you to send `/approve_live PlayRank`.
5. Only `/approve_live PlayRank` can trigger the actual live run.

### Cleanup
1. Send `/preflight AuraLCI` or `/live AuraLCI`.
2. If safe transient cleanup candidates exist, Repo-Chief writes a pending cleanup approval.
3. Send `/approve_cleanup AuraLCI` to remove only those safe candidates.
4. If manual-review items remain, live mode stays blocked.

## Dry-Run vs Live
Dry-run:
- default and safe
- no repo modifications
- no commits
- still writes reports, summaries, and ideas

Live:
- bounded fixes only
- checks rerun after changes when relevant
- commits only when repo policy allows it and checks pass
- Telegram-triggered live runs always require explicit `/approve_live <repo>`

## Trust Guarantees
- No Telegram-triggered live action executes immediately.
- No live action proceeds if preflight still requires manual review.
- No unsafe auto-cleaning is performed.
- Dry-run remains truthful and non-mutating.
- CLI use of `scripts/run_repo_chief.py` remains available for direct local operator use.

## Suggested First Operator Session
1. `/help`
2. `/status`
3. `/repos`
4. `/dryrun PlayRank`
5. `/preflight PlayRank`
6. `/live PlayRank`
7. `/approve_live PlayRank`

## Local Bridge CLI
Use the deterministic bridge directly from the workspace if needed:

```powershell
python .\scripts\operator_commands.py --message "/help"
python .\scripts\operator_commands.py --message "/dryrun PlayRank"
python .\scripts\operator_commands.py --message "/live PlayRank"
```
