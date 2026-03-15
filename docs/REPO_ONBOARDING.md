# Repo Onboarding

## Add a New Repository
1. Add a new entry to `repos.local.json` or your private repo config file.
2. Set `name`, `path`, `default_branch`, and an ecosystem hint.
3. Choose checks that match the repo.
4. Define `docs_expected` for the repo's maturity and collaboration needs.

## Choose Checks Carefully
- Python repos usually want `pytest`, `ruff`, and `syntax`.
- Node repos usually want `lint`, `test`, and `build` when scripts exist.
- Generic repos should at minimum use README, status, and TODO scanning.

## Documentation Expectations
Include whichever docs matter most:
- `README.md`
- `QUICKSTART.md`
- `CONTRIBUTING.md`
- `ARCHITECTURE.md`
- `.env.example`

## Recommended Rollout
1. Start with `allow_auto_fix=false`.
2. Start with `allow_auto_commit=false`.
3. Run dry-run first.
4. Inspect `outputs/repo-reports/` and the aggregate summary.
5. Enable auto-fix and auto-commit only after validation.

## Validation Standard
- the repo path exists locally
- checks are meaningful and runnable
- generated docs fit the repo
- no unsafe paths such as secrets or infra are included in the automated scope
