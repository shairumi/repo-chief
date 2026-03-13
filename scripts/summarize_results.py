from __future__ import annotations

import json
from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import RepoReport, RunSummary, dataclass_to_dict, utc_now_iso


def _report_to_markdown(report: RepoReport) -> str:
    findings_block = "\n".join(
        f"- {finding.priority} | {finding.title}: {finding.details}" for finding in report.findings
    ) or "- none"
    checks_block = "\n".join(
        f"- {check.status.upper()} | {check.name} | {check.summary}" for check in report.checks
    ) or "- none"
    docs_block = "\n".join(f"- {item}" for item in report.docs_created_or_updated) or "- none"
    fixes_block = "\n".join(f"- {fix.description}" for fix in report.fixes) or "- none"
    ideas_block = "\n".join(f"- {item}" for item in report.project_ideas) or "- none"
    commits_block = "\n".join(f"- {item}" for item in report.commits) or "- none"
    blockers_block = "\n".join(f"- {item}" for item in report.top_blockers) or "- none"
    actions_block = "\n".join(f"- {item}" for item in report.next_actions) or "- none"
    return f"""# Repo Report: {report.repo_name}

- Timestamp: {report.timestamp}
- Path: {report.repo_path}
- Ecosystem: {report.ecosystem}
- Branch: {report.git_branch or "unknown"}
- Accessible: {report.accessible}

## Findings
{findings_block}

## Checks
{checks_block}

## Applied Fixes
{fixes_block}

## Docs Created Or Updated
{docs_block}

## Project Ideas
{ideas_block}

## Commits
{commits_block}

## Top Blockers
{blockers_block}

## Next Actions
{actions_block}
"""


def write_repo_report(report: RepoReport, output_dir: Path) -> str:
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / f"{report.repo_name}.md"
    target.write_text(_report_to_markdown(report), encoding="utf-8")
    return str(target)


def build_summary(reports: list[RepoReport], mode: str, telegram_status: str = "not-attempted") -> RunSummary:
    checks_passed = sum(1 for report in reports for check in report.checks if check.status == "passed")
    checks_failed = sum(1 for report in reports for check in report.checks if check.status == "failed")
    commits = [commit for report in reports for commit in report.commits]
    docs = [doc for report in reports for doc in report.docs_created_or_updated]
    blockers = [blocker for report in reports for blocker in report.top_blockers][:10]
    actions = [action for report in reports for action in report.next_actions][:10]
    return RunSummary(
        timestamp=utc_now_iso(),
        mode=mode,
        repos_scanned=[report.repo_name for report in reports],
        commits_made=commits,
        checks_passed=checks_passed,
        checks_failed=checks_failed,
        docs_created_or_updated=docs,
        project_suggestions_count=sum(len(report.project_ideas) for report in reports),
        top_blockers=blockers,
        next_recommended_actions=actions,
        telegram_status=telegram_status,
        repo_reports=[dataclass_to_dict(report) for report in reports],
    )


def _summary_to_markdown(summary: RunSummary) -> str:
    commits_block = "\n".join(f"- {item}" for item in summary.commits_made) or "- none"
    blockers_block = "\n".join(f"- {item}" for item in summary.top_blockers) or "- none"
    actions_block = "\n".join(f"- {item}" for item in summary.next_recommended_actions) or "- none"
    repos_text = ", ".join(summary.repos_scanned) if summary.repos_scanned else "none"
    return f"""# Repo-Chief Run Summary

- Timestamp: {summary.timestamp}
- Mode: {summary.mode}
- Repos scanned: {repos_text}
- Commits made: {len(summary.commits_made)}
- Checks passed: {summary.checks_passed}
- Checks failed: {summary.checks_failed}
- Docs created or updated: {len(summary.docs_created_or_updated)}
- Project suggestions: {summary.project_suggestions_count}
- Telegram status: {summary.telegram_status}

## Commits
{commits_block}

## Top Blockers
{blockers_block}

## Next Recommended Actions
{actions_block}
"""


def write_summary_files(summary: RunSummary, output_dir: Path) -> tuple[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    markdown_path = output_dir / "latest-summary.md"
    json_path = output_dir / "latest-summary.json"
    markdown_path.write_text(_summary_to_markdown(summary), encoding="utf-8")
    json_path.write_text(json.dumps(dataclass_to_dict(summary), indent=2), encoding="utf-8")
    return str(markdown_path), str(json_path)


__all__ = ["build_summary", "write_repo_report", "write_summary_files"]
