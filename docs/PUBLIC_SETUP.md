# Public Setup

## Prerequisites
- Python 3.11 or newer
- Git
- Local clones of the repositories you want Repo-Chief to manage
- Optional: OpenClaw and Telegram if you want operator-bot workflows

## Clone And Prepare
```powershell
git clone https://github.com/REPLACE_ME/repo-chief.git
cd repo-chief
python -m venv .venv
.venv\Scripts\activate
```

Install your dependencies using your preferred workflow for this repo.

## Create Local Config From Examples
1. Copy `.env.example` to `.env`.
2. Copy `config/repos.example.json` to `repos.local.json`.
3. Edit `repos.local.json` with your actual local repository paths.
4. Optionally set `REPO_CHIEF_REPOS_FILE` in `.env` if you want the repo config somewhere else.

Repo-Chief resolves repo config in this order:
1. `REPO_CHIEF_REPOS_FILE`
2. `repos.local.json`
3. tracked `repos.json`

## Start Safe
Run dry-run first:

```powershell
python .\scripts\run_repo_chief.py --dry-run --repo ExamplePythonRepo
```

Validate config:

```powershell
python .\scripts\run_repo_chief.py --validate-config
```

## Avoid Unsafe Live Mode
- keep `allow_auto_fix=false` and `allow_auto_commit=false` at first
- review generated reports before enabling live mode
- use Telegram `/live <repo>` only to create a proposal
- use `/approve_live <repo>` only after review
- never point Repo-Chief at repositories you are not comfortable maintaining locally

## Helpful Docs
- [docs/TELEGRAM_SETUP.md](TELEGRAM_SETUP.md)
- [docs/OPENCLAW_SETUP.md](OPENCLAW_SETUP.md)
- [docs/SAFETY_POLICY.md](SAFETY_POLICY.md)
