# Telegram Setup

## Goal
Connect a Telegram bot to Repo-Chief safely through OpenClaw without committing secrets.

## Create A Bot
1. Open Telegram and message `@BotFather`.
2. Run `/newbot`.
3. Follow the prompts.
4. Store the bot token in your local `.env` or local OpenClaw config only.

Do not commit the token.

## Store The Token Safely
Recommended options:
- local `.env`
- local OpenClaw config outside this repo
- a local token file referenced by OpenClaw

Never store a real token in version-controlled files.

## Connect Telegram To OpenClaw
1. Add Repo-Chief as a named OpenClaw agent.
2. Bind the intended Telegram account to that agent.
3. Restart the OpenClaw gateway.
4. Pair the Telegram user if your OpenClaw DM policy requires pairing.

Use the sanitized example config in [docs/OPENCLAW_TELEGRAM_CONFIG_EXAMPLE.json](OPENCLAW_TELEGRAM_CONFIG_EXAMPLE.json).

## Verify The Correct Bot Starts
- check OpenClaw logs
- confirm the intended Telegram account id is bound to `repo-chief`
- send `/help` and confirm Repo-Chief returns the control panel

## Pairing Flow
Typical flow:
1. DM the bot.
2. Receive a pairing code.
3. Approve the pairing in OpenClaw.
4. Send `/help`.

## Troubleshooting Wrong Bot Or Provider
- confirm the binding uses the correct Telegram `accountId`
- confirm the legacy single-bot config is not still overriding multi-account config
- restart the gateway after config changes
- test from CLI first if Telegram routing looks wrong

CLI test:

```powershell
openclaw agent --agent repo-chief --message "/help"
```
