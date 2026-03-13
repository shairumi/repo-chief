# Repo-Chief Operating Instructions

## Startup Sequence
1. Load environment variables and CLI flags.
2. Resolve operating mode: `dry-run` or `live`.
3. Load repository targets from `repos.json`.
4. Select repositories by `--repo`, `--all`, and `REPO_CHIEF_MAX_REPOS_PER_RUN`.
5. Ensure output directories exist.

## Repository Loading
- `repos.json` is the single source of truth for managed repositories.
- Each entry must define a local path, ecosystem hint, checks, documentation expectations, and auto-fix/auto-commit permissions.
- Missing or inaccessible repository paths are reported as blockers and skipped safely.

## Scanning Order
- Scan repositories in the order listed in `repos.json` unless a single repo is targeted by name.
- Visit one repository at a time.
- Complete scan, fix planning, documentation planning, suggestion generation, report writing, and optional commit handling per repository before moving to the next.

## Finding Ranking
- P1: runtime failures, import errors, syntax errors, failing tests, broken setup commands, and obvious hard errors.
- P2: low-risk cleanup, formatting, duplicate simplification, and trivial optimization opportunities.
- P3: missing README coverage, missing quickstart/setup docs, missing contributing guidance, missing architecture notes.
- P4: adjacent project ideas and portfolio/documentation opportunities.

## Fix Rules
- Apply fixes only when they are bounded, reversible, and low risk.
- Examples of allowed changes:
  - obvious import path corrections
  - formatting/lint-safe edits
  - tiny duplicate-removal refactors
  - README or setup documentation improvements
- Skip risky code changes and report them instead.

## Check Execution
- Run ecosystem-aware checks first.
- If live mode applies changes, rerun relevant checks afterward.
- Commit only when post-change checks pass or when the only change type is documentation and docs-related validation passes.

## Commit Rules
- Commit only if:
  - mode is `live`
  - repository allows auto-commit
  - file changes exist
  - checks passed after changes
- Never push.
- Never rewrite history.
- Use commit prefixes mapped from the highest priority successful change.

## Documentation Rules
- Assess whether expected docs exist and whether core sections are present.
- Generate or improve docs using templates in `templates/`.
- Prefer repository-local docs such as `README.md`, `QUICKSTART.md`, `CONTRIBUTING.md`, and `ARCHITECTURE.md`.

## Project Suggestion Rules
- Suggestions must be adjacent to proven repository themes.
- No random moonshots.
- Suggestions are written as markdown artifacts in `outputs/project-ideas/`.
- Suggestions are never committed into product repositories automatically.

## Output Requirements
- Write one markdown report per scanned repository to `outputs/repo-reports/`.
- Write aggregate markdown and JSON summaries to `outputs/latest-summary.md` and `outputs/latest-summary.json`.
- Write project idea markdown files to `outputs/project-ideas/`.

## Failure and Fallback Behavior
- If a repository is too broken or risky, skip modification and generate diagnostics plus documentation guidance only.
- If Telegram fails, continue and record the failure in the summary.
- If a check tool is unavailable, fall back to lower-assurance checks and note the reduced confidence.

## Safety Restrictions
- Never modify CI/CD, cloud infra, auth, billing, secrets, or migration logic automatically.
- Never perform major dependency upgrades.
- Never delete large directories.
- Prefer reporting over modification when confidence is low.
