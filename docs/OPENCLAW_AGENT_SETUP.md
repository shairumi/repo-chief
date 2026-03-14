# OpenClaw Agent Setup

## Goal
Run Repo-Chief from OpenClaw as a local maintenance agent with Telegram notifications and a nightly dry-run schedule.

## Create The Agent
1. Create a new OpenClaw agent named `repo-chief`.
2. Point the agent workspace at `C:/Users/User/OneDrive/AI_Agents_Apps/github_agent/repo-chief`.
3. Use the repository root as the working directory for all commands.

## Configure Environment
1. Copy `.env.example` to `.env` if it does not already exist.
2. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
3. Set `REPO_CHIEF_MODE=dry-run` for the initial rollout.
4. Update `repos.json` with real repository paths before the first scheduled run.

## Bind Telegram
1. Create or choose the Telegram chat or channel that should receive Repo-Chief summaries.
2. Add the bot to that destination.
3. Put the destination ID into `TELEGRAM_CHAT_ID`.
4. Test the integration with `python scripts/notify_telegram.py --test`.

## Schedule A Nightly Cron Job
1. Start with dry-run mode on a single repo.
2. Expand to `--all` only after the validation report is clean.
3. Use a nightly schedule such as `0 2 * * *` in the OpenClaw scheduler.
4. Suggested command: `python scripts/run_repo_chief.py --dry-run --all`.

## Trigger From OpenClaw CLI
Use the agent trigger below for an ad hoc dry-run:

```text
openclaw agent --agent repo-chief --message "Run repo maintenance dry-run"
```

## Safe Live Rollout
1. Run `python scripts/run_repo_chief.py --validate-config`.
2. Confirm each managed repository has a clean working tree.
3. Enable `allow_auto_commit` only for repositories that have a maintenance branch policy in place.
4. Switch OpenClaw to `python scripts/run_repo_chief.py --live --repo <repo-name>` only after the dry-run output is stable.
