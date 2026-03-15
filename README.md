# Repo-Chief

Repo-Chief is an autonomous repository maintenance agent that scans local codebases, proposes bounded improvements, and supports Telegram-based operator workflows with explicit approval before live changes.

## Why It Exists
Managing multiple repositories often produces the same maintenance drift:
- missing docs
- stale setup instructions
- noisy low-value issues mixed with real problems
- unsafe temptation to automate too much too early

Repo-Chief is built to keep that maintenance loop local, reviewable, and operator-safe.

## What Repo-Chief Does
- scans configured repositories one at a time
- runs ecosystem-aware checks
- ranks findings by priority
- proposes or applies bounded docs/config/code cleanup
- performs preflight cleanliness analysis before live actions
- generates reports, summaries, and project ideas
- supports deterministic Telegram operator commands
- requires explicit approval before Telegram-triggered live maintenance
- tracks lightweight operator feedback, weekly priorities, scorecards, golden repos, and postmortem rules

## Core Features
- deterministic operator commands first, free-form reasoning second
- safe dry-run by default
- human approval gating for live maintenance
- preflight cleanup proposals with explicit approval
- local-only commits, never pushes
- markdown and JSON output artifacts for reporting
- public-safe example configuration and setup docs

## Architecture
```text
Telegram
  |
OpenClaw Gateway
  |
Repo-Chief Agent
  |
Repo Analysis + Preflight + Fix Proposal
  |
Reports / Approvals / Scorecard / Local Commits
```

Key modules:
- `scripts/run_repo_chief.py` - main run orchestration
- `scripts/operator_commands.py` - deterministic operator command bridge
- `scripts/scan_repo.py` - repo loading and scan orchestration
- `scripts/run_checks.py` - ecosystem-aware checks
- `scripts/apply_fixes.py` - bounded fixes and commit flow
- `scripts/preflight_cleanup.py` - dirty worktree analysis and safe cleanup
- `scripts/summarize_results.py` - markdown and JSON summaries
- `scripts/improvement_state.py` - feedback, priorities, scorecard, golden repos, and postmortem helpers

## Telegram Operator Workflow
Example commands:
- `/help`
- `/repos`
- `/dryrun PlayRank`
- `/summary`
- `/live PlayRank`
- `/approve_live PlayRank`
- `/scorecard`
- `/golden`

Flow:
1. Start with `/dryrun <repo>`.
2. Review the report and summary.
3. Use `/live <repo>` to create a proposal only.
4. Use `/approve_live <repo>` only after review.
5. Use `/approve_cleanup <repo>` only when safe cleanup is proposed.

See [docs/TELEGRAM_OPERATOR_WORKFLOW.md](docs/TELEGRAM_OPERATOR_WORKFLOW.md), [docs/TELEGRAM_SETUP.md](docs/TELEGRAM_SETUP.md), and [docs/OPENCLAW_SETUP.md](docs/OPENCLAW_SETUP.md).

## Safety Model
- dry-run remains non-mutating
- live mode stays distinct from dry-run
- Telegram-triggered live runs never execute immediately
- preflight cleanup remains explicit and limited to safe candidates
- Repo-Chief never pushes
- Repo-Chief avoids unsafe areas such as secrets, infra, CI/CD, billing, auth, and migrations

## Local Setup
1. Clone the repository.
2. Create a virtual environment and install dependencies.
3. Copy `.env.example` to `.env`.
4. Copy `config/repos.example.json` to `repos.local.json` or another private path.
5. Optionally set `REPO_CHIEF_REPOS_FILE` in `.env`.
6. Run a dry-run first:

```powershell
python .\scripts\run_repo_chief.py --dry-run --repo ExamplePythonRepo
```

The tracked `repos.json` is a sanitized public template. Repo-Chief will prefer `repos.local.json` automatically when it exists.

## Public Repo Usage Notes
- do not commit real tokens or machine-specific config
- keep `.env`, `repos.local.json`, and runtime `outputs/` untracked
- use the files under `examples/` and `config/` as references only
- if you publish your own fork, rotate any tokens that may have been used previously in a local private copy

## Repository Structure
```text
repo-chief/
  config/
  docs/
  examples/
  outputs/
  scripts/
  templates/
  tests/
  repos.json
  .env.example
```

## Project Status
Current status:
- local-first operator bot
- deterministic Telegram command layer implemented
- approval gating for live maintenance implemented
- lightweight self-improvement and scorecard layer implemented
- public-safe setup and release docs included

Roadmap:
- dependency packaging metadata
- richer example outputs
- improved provider-agnostic setup docs

## Contributing
Contributions should preserve the project's trust model:
- keep changes bounded
- keep dry-run truthful
- do not weaken safety checks
- prefer explicit configuration over hidden magic

Read [docs/PUBLIC_SETUP.md](docs/PUBLIC_SETUP.md), [docs/SAFETY_POLICY.md](docs/SAFETY_POLICY.md), and [docs/PUBLIC_RELEASE_CHECKLIST.md](docs/PUBLIC_RELEASE_CHECKLIST.md) before publishing changes.
For tests, see [docs/TESTING.md](docs/TESTING.md).

## License
MIT. See [LICENSE](LICENSE).
