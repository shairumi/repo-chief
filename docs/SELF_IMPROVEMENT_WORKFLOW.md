# Self-Improvement Workflow

## Goal
Keep Repo-Chief lightweight, local, and operator-guided while still improving over time from real feedback.

## Files
- Feedback log: `outputs/operator-feedback.jsonl`
- Weekly priorities: `config/weekly_priorities.json`
- Scorecard: `outputs/scorecard.json` and `outputs/scorecard.md`
- Golden repos: `config/golden_repos.json`
- Postmortems: `outputs/postmortems.jsonl`

## How To Give Feedback
Use the operator command:

```text
/feedback PlayRank
```

Repo-Chief returns the exact JSON template and target path. Add one JSON object per line to `outputs/operator-feedback.jsonl`.

Feedback fields:
- `timestamp`
- `repo`
- `run_mode`
- `what_was_useful`
- `what_was_noisy`
- `what_was_missed`
- optional `rating`

Only log real operator feedback. Do not fabricate calibration signals.

## Weekly Priorities
Edit `config/weekly_priorities.json` to set the current focus:
- reliability
- docs
- speed
- noise reduction
- safer live runs

Repo-Chief reads this file and includes the active priorities in summaries and operator status output.

## Scorecard
The scorecard is intentionally small and local. It tracks:
- total runs
- dry-runs
- live runs
- runs with zero manual follow-up
- real issues caught
- safe fixes committed
- rollbacks required
- noisy findings count
- blocked live runs count

Interpretation:
- rising `runs_with_zero_manual_follow_up` usually means higher operator trust
- rising `noisy_findings_count` means summaries are drifting toward clutter
- rising `blocked_live_runs_count` means live readiness is still too fragile

## Golden Repos
Set 2-3 known reference repos in `config/golden_repos.json`.

Use:

```text
/golden
```

Repo-Chief runs dry-run checks across that set and returns a compact regression summary. This is not a benchmark harness. It is only a simple reference pass.

## Postmortems To Rules
Log misses to `outputs/postmortems.jsonl` with:
- `miss`
- `cause`
- `rule_added`
- `follow_up_action`
- `status`

If a postmortem adds a real rule, Repo-Chief can surface it in the summary under `I changed`.

## I Learned / I Changed
Repo-Chief only adds these sections when there is actual new calibration input:
- new operator feedback
- a changed weekly priority set
- a new postmortem rule

If nothing new was learned or changed, those sections stay out of the summary.
