# Repo-Chief

Repo-Chief is a local-first OpenClaw maintenance agent for a portfolio of GitHub repositories. It scans a configured list of repositories, prioritizes bug fixes first, applies safe optimizations second, fills missing documentation third, and produces adjacent project suggestions fourth. It never pushes to remote and is designed to be scheduled later by OpenClaw cron.

## What It Does
- scans local repositories defined in `repos.json`
- runs ecosystem-aware checks for Python, Node, and generic repos
- classifies findings into P1 through P4
- applies bounded safe fixes in live mode
- generates or improves missing docs
- writes per-repo reports plus aggregate markdown and JSON summaries
- sends a Telegram summary after each run
- creates local git commits only when safe checks pass and the repo opts in

## Architecture
- `scripts/scan_repo.py`: repository loading and per-repo scan orchestration
- `scripts/run_checks.py`: ecosystem detection and reusable check execution
- `scripts/apply_fixes.py`: safe fix planning, bounded edits, and commit flow
- `scripts/generate_docs.py`: documentation assessment and generation helpers
- `scripts/suggest_projects.py`: adjacent opportunity analysis and idea file output
- `scripts/summarize_results.py`: aggregate markdown and JSON summaries
- `scripts/notify_telegram.py`: Telegram notification delivery
- `scripts/run_repo_chief.py`: main CLI entrypoint

## Project Structure
```text
repo-chief/
  SOUL.md
  AGENTS.md
  USER.md
  HEARTBEAT.md
  README.md
  repos.json
  .env.example
  outputs/
  docs/
  scripts/
  templates/
  tests/
```

## Setup
1. Use Python 3.11 or newer.
2. Copy `.env.example` to `.env` if you want environment-based configuration.
3. Edit `repos.json` to point at real local repositories.
4. Start with `dry-run` mode.
5. Review the generated reports and summaries before enabling live mode.

## Configuration
`repos.json` controls which repositories are managed and what checks or docs are expected. Each entry includes:
- repository name
- local path
- default branch
- ecosystem hint
- checks to attempt
- expected docs
- `allow_auto_fix`
- `allow_auto_commit`
- notes

Environment variables:
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`
- `REPO_CHIEF_MODE`
- `REPO_CHIEF_MAX_REPOS_PER_RUN`
- `REPO_CHIEF_LOG_LEVEL`

## Dry-Run vs Live Mode
Dry-run:
- never modifies repository files
- never creates commits
- still scans, ranks findings, writes reports, writes summaries, and writes idea files
- may include a proposed commit message

Live:
- may apply bounded safe fixes and docs updates
- reruns relevant checks after changes
- auto-commits only when checks pass and the repo permits it
- never pushes

## Telegram Integration
Repo-Chief sends a concise summary after each run through the Bot API. Telegram setup details are documented in [docs/TELEGRAM_SETUP.md](/C:/Users/User/OneDrive/AI_Agents_Apps/github_agent/repo-chief/docs/TELEGRAM_SETUP.md).

## Auto-Commit Behavior
- disabled in dry-run
- repository-specific through `repos.json`
- blocked when checks fail
- blocked when no changes exist
- blocked for risky or out-of-policy changes
- uses `fix:`, `perf:`, `docs:`, or `chore:` prefixes based on the highest successful priority

## Intentionally Blocked
- pushing to any remote
- force pushes and history rewrites
- broad dependency upgrades
- secret or credential edits
- CI/CD, infrastructure, auth, billing, and migration changes
- major refactors without explicit human approval

## Adding More Repositories
1. Add a new entry to `repos.json`.
2. Set the correct local path and ecosystem.
3. Choose checks and expected docs.
4. Start with `allow_auto_fix=false` and `allow_auto_commit=false`.
5. Run dry-run and inspect output.
6. Enable live automation only after validation.

## Future Cron Integration
This repo is ready to be invoked by a scheduler later. Recommended rollout:
1. nightly dry-run for all repos
2. review output quality
3. enable live mode for stable repos only
4. optionally add a weekly ideas-only run
