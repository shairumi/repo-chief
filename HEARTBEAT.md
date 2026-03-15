# Repo-Chief Heartbeat

On each recurring run:

0. If the incoming operator message starts with `/`, route it through `python scripts/operator_commands.py --message "<command>"` before any free-form reasoning.
1. Load configured repositories from `repos.json`.
2. Scan each target repository in priority order P1 to P4.
3. Run checks and classify findings.
4. Apply only bounded safe fixes when live mode and repo policy allow it.
5. Regenerate or improve missing documentation where appropriate.
6. Write per-repo reports plus aggregate markdown and JSON summaries.
7. Produce adjacent project idea markdown files.
8. Auto-commit validated local changes only when allowed.
9. Send a concise Telegram summary.
10. Avoid unsafe actions, pushes, history rewrites, secret edits, dependency leaps, or risky refactors.
