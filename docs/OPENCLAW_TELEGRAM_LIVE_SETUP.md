# OpenClaw Telegram Live Setup

## Goal
Run Repo-Chief as a named OpenClaw agent behind a dedicated Telegram bot account without committing local machine paths or secrets.

## What Stays Local
- your OpenClaw config file
- your Telegram bot token
- your local OpenClaw credential files
- your local install path for the OpenClaw CLI

Keep all of that outside this repository.

## Public-Safe Reference Files
- `docs/OPENCLAW_TELEGRAM_CONFIG_EXAMPLE.json`
- `docs/OPENCLAW_SETUP.md`
- `docs/TELEGRAM_SETUP.md`

## Recommended Telegram Structure
Use explicit Telegram accounts and bindings so Repo-Chief does not steal traffic from another bot.

Core ideas:
- a dedicated Telegram account id for Repo-Chief
- an explicit binding from that account id to the `repo-chief` agent
- pairing-first or allowlist-first DM policy

## Safe Token Workflow
1. Keep placeholder values in version-controlled examples.
2. Put the real token in your local OpenClaw config or a local token file.
3. Never commit the local token source.

## Agent Entry Example
```json
{
  "id": "repo-chief",
  "name": "Repo Chief",
  "workspace": "C:\\REPLACE_ME\\path\\to\\repo-chief"
}
```

## Binding Example
```json
{
  "agentId": "repo-chief",
  "match": {
    "channel": "telegram",
    "accountId": "repochief"
  }
}
```

## Verification Flow
1. Start or restart your local OpenClaw gateway.
2. Check logs for the intended Telegram account.
3. Pair the Telegram user if your policy requires it.
4. Send `/help`.
5. Confirm Repo-Chief returns the operator control panel.
6. Start with `/dryrun <repo>`.

## Safety Notes
- Telegram-triggered live runs still require `/approve_live <repo>`.
- Keep nightly automation on dry-run first.
- Use local token files or local config for secrets.

## Troubleshooting
- wrong bot starts: check the Telegram account id binding
- wrong workspace replies: check the agent binding order
- free-form response instead of command flow: make sure you are sending a supported `/command`
