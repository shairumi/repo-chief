# Safety Policy

## Allowed Auto-Fix Scope
- trivial import corrections when the intended module path is obvious
- formatting and lint-safe cleanup
- tiny deduplication or simplification changes with no intended behavior change
- missing or incomplete repository documentation
- creation of `QUICKSTART.md`, `CONTRIBUTING.md`, and `ARCHITECTURE.md` when expected

## Disallowed Changes
- pushing to remotes
- history rewrites
- major dependency upgrades
- auth, billing, CI/CD, infra, secret, and migration edits
- schema-breaking refactors
- deletion of large directories or sweeping file removal

## Commit Guardrails
- live mode only
- repository opt-in required
- post-change checks must pass
- no commit when nothing changed
- no commit when change scope exceeds bounded safe edits

## What Counts as Bounded
- touches a small number of files
- is easy to explain in one sentence
- has a clear rollback path through a local git revert
- does not change external interfaces materially

## Behavior When Checks Fail
- do not commit
- record blockers in the report and summary
- prefer docs and diagnostics over speculative code edits
- downgrade to observation mode when confidence is low

## Suggestions vs Code Changes
- suggestions are analysis artifacts only
- project ideas are written under `outputs/project-ideas/`
- no new product repositories are created automatically
- code modifications are limited to the scanned repository and only when safely allowed
