# Public Release Checklist

- rotate any previously used Telegram bot tokens before publication
- verify no secrets are present in git history or the working tree
- verify `.gitignore` covers local config, secrets, and runtime outputs
- confirm `repos.json`, `config/repos.example.json`, and OpenClaw examples are sanitized
- run tests
- run a dry-run on a sample local repo
- confirm README and docs are public-ready
- confirm output examples are sanitized
- confirm `LICENSE` is present
- push to GitHub only after the audit passes
