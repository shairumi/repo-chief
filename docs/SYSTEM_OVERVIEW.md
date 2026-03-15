# System Overview

Repo-Chief operates as a local batch agent for repository maintenance and portfolio strategy.

## Flow
1. Configuration ingestion
   - Load CLI options, environment variables, and the active repo config file.
   - Select one repo or a bounded list of repos for the current run.
2. Repository scanning
   - Inspect local path, git metadata, ecosystem signals, and expected documentation.
   - Create a baseline metadata snapshot.
3. Checks
   - Detect available validation commands by ecosystem.
   - Run Python, Node, or generic checks and capture structured results.
4. Fix application
   - Evaluate findings against safety policy.
   - Apply only bounded, high-confidence fixes in live mode.
5. Documentation generation
   - Assess README completeness and setup guidance.
   - Generate or improve docs using templates.
6. Project suggestion generation
   - Study repository purpose, docs gaps, TODOs, and ecosystem patterns.
   - Produce adjacent opportunity markdown files.
7. Summarization
   - Write per-repo markdown reports plus aggregate markdown and JSON summaries.
8. Telegram notification
   - Send a concise run summary and surface any blockers.

## Design Notes
- All operations are local to the filesystem.
- Git is used only for local status, staged changes, and local commits.
- Telegram is optional and failure-tolerant.
- The system prefers deterministic standard-library Python utilities.
