# Telegram Setup

## How It Works
Repo-Chief sends a concise text summary through the Telegram Bot API after each run. The notifier reads credentials from environment variables and posts a formatted message to a chat.

## Required Environment Variables
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

## Getting a Bot Token
1. Open Telegram and start a chat with `@BotFather`.
2. Run `/newbot`.
3. Follow the prompts to create a bot.
4. Copy the resulting bot token into `TELEGRAM_BOT_TOKEN`.

## Getting a Chat ID
Options:
- send a message to the bot and inspect updates using the Bot API
- add the bot to a private channel or group and inspect the channel/group id

Example update lookup:
```powershell
Invoke-RestMethod "https://api.telegram.org/bot$env:TELEGRAM_BOT_TOKEN/getUpdates"
```

## Test Command Example
```powershell
python .\scripts\notify_telegram.py --message "Repo-Chief test notification"
```

## Troubleshooting
- `401 Unauthorized`: the bot token is invalid.
- `400 chat not found`: the chat id is wrong or the bot lacks access.
- silent failure in runs: check whether env vars are populated and whether outbound network access is allowed in the execution environment.
- long summaries: Repo-Chief chunks long messages automatically.
