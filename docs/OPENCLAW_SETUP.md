# OpenClaw Setup

## Goal
Run Repo-Chief as a named OpenClaw agent and route Telegram traffic to it safely.

## Where OpenClaw Config Lives
OpenClaw config is typically stored outside this repository in your local OpenClaw home directory.

Use your local installation paths. Do not commit those local config files into Repo-Chief.

## Add Repo-Chief As A Named Agent
Add an agent entry similar to:

```json
{
  "id": "repo-chief",
  "name": "Repo Chief",
  "workspace": "C:\\REPLACE_ME\\path\\to\\repo-chief"
}
```

## Route Telegram To Repo-Chief
Add a binding similar to:

```json
{
  "agentId": "repo-chief",
  "match": {
    "channel": "telegram",
    "accountId": "repochief"
  }
}
```

## Start And Stop The Gateway
Use your local OpenClaw CLI commands to:
- stop the daemon
- start the daemon
- run the gateway in the foreground when debugging
- inspect logs

The exact command path depends on your local installation.

## Test From CLI First
Before testing Telegram, verify routing from OpenClaw CLI:

```powershell
openclaw agent --agent repo-chief --message "/help"
openclaw agent --agent repo-chief --message "/dryrun ExamplePythonRepo"
```

## Then Test Telegram
1. Pair the Telegram user if required.
2. Send `/help`.
3. Confirm Repo-Chief returns the control panel.
4. Start with `/dryrun <repo>`.

## Related Docs
- [docs/TELEGRAM_SETUP.md](TELEGRAM_SETUP.md)
- [docs/OPENCLAW_TELEGRAM_LIVE_SETUP.md](OPENCLAW_TELEGRAM_LIVE_SETUP.md)
