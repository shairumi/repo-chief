# Nightly Automation Setup

## Goal
Add safe nightly automation without enabling unattended live commits by default.

## Recommended Rollout
### Stage 1: Nightly Dry-Run Only
Start with one nightly dry-run across configured repositories.

Why:
- validates reports and summaries
- validates Telegram routing
- preserves dry-run truthfulness
- avoids silent repo drift

Suggested OpenClaw cron message:

```text
Run repo maintenance dry-run across configured repos and send a concise summary.
```

### Stage 2: Weekly Ideas Review
Optionally add a weekly ideas-only or ideas-focused message after dry-run quality is stable.

### Stage 3: Selective Live Review
Only after confidence is established:
- keep live runs repo-specific
- require `/live <repo>` followed by `/approve_live <repo>`
- do not create unattended live cron jobs by default

## Difference Between Dry-Run And Live
Dry-run:
- safe default
- writes reports and summaries
- never edits target repos
- never commits

Live:
- may apply bounded safe changes
- may commit only when checks pass and repo policy allows it
- Telegram-triggered live runs require explicit approval every time

## Example OpenClaw Cron Commands
Add a disabled nightly dry-run first:

```powershell
openclaw cron add --name repo-chief-nightly-dry-run --agent repo-chief --cron "0 2 * * *" --tz "America/New_York" --message "Run repo maintenance dry-run across configured repos and send a concise summary." --disabled
```

Run it manually before enabling:

```powershell
openclaw cron run --name repo-chief-nightly-dry-run
```

## Suggested Initial Schedule
- nightly at `0 2 * * *`
- timezone: `America/New_York`
- mode: dry-run only

## Optional Later Schedule
Do not automate live mode broadly. If you later add a selective review message, keep it human-in-the-loop:

```text
Review Repo-Chief live readiness for PlayRank and prepare a proposal only. Do not execute live changes without approval.
```

This still requires `/approve_live PlayRank` in Telegram before any live run happens.

## Example Cron Messages For OpenClaw
- Nightly dry-run:
  `Run repo maintenance dry-run across configured repos and send a concise summary.`
- Weekly project ideas:
  `Review the latest repo reports and summarize new adjacent project ideas for the configured repos.`
- Future live review:
  `Review Repo-Chief live readiness for PlayRank and prepare a proposal only. Do not execute live changes without approval.`

## Troubleshooting
### Wrong Bot
- confirm `bindings[].match.accountId` points to the `repo-chief` agent
- confirm the intended Telegram account is the one starting in OpenClaw logs
- confirm the legacy single-account Telegram key is not still overriding multi-account config

### Wrong Provider Or Agent Routing
- check `agents list --bindings --json`
- restart the OpenClaw gateway after config edits
- verify the message reaches the `repo-chief` workspace

### Wrong Behavior In Telegram
- if `/help` is not returning the control panel, the message is probably not being routed into the Repo-Chief workspace
- if free-form conversation is happening instead of command handling, make sure the operator is sending a supported `/command`
- if a live run does not execute after `/approve_live <repo>`, inspect `outputs/pending-approvals.json` for stale or cancelled approval state
