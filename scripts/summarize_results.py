from __future__ import annotations

import json
from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import RepoReport, RunSummary, dataclass_to_dict, utc_now_iso


def _docs_field_name(mode: str) -> str:
    return "docs_created_or_updated" if mode == "live" else "proposed_docs_updates"


def _docs_section_title(mode: str) -> str:
    return "Docs Created Or Updated" if mode == "live" else "Proposed Docs Updates"


def _fixes_section_title(mode: str) -> str:
    return "Applied Fixes" if mode == "live" else "Proposed Fixes"


def _summary_fixes_title(mode: str) -> str:
    return "Fixes Applied" if mode == "live" else "Proposed Fixes"


def _is_actionable_fix(fix: dict) -> bool:
    return bool(fix.get("files_changed")) or fix.get("applied", False)


def _report_payload(report: RepoReport) -> dict:
    payload = dataclass_to_dict(report)
    docs = payload.pop("docs_created_or_updated", [])
    payload[_docs_field_name(report.mode)] = docs
    return payload


def _summary_payload(summary: RunSummary) -> dict:
    payload = dataclass_to_dict(summary)
    docs = payload.pop("docs_created_or_updated", [])
    payload[_docs_field_name(summary.mode)] = docs
    payload["repo_reports"] = [_report_payload_obj(report, summary.mode) for report in payload.get("repo_reports", [])]
    return payload


def _report_payload_obj(report: dict, mode: str) -> dict:
    payload = dict(report)
    report_mode = payload.get("mode", mode)
    docs_key = _docs_field_name(report_mode)
    if "docs_created_or_updated" in payload:
        payload[docs_key] = payload.pop("docs_created_or_updated", [])
    else:
        payload[docs_key] = payload.get(docs_key, [])
    return payload


def _materialized_fixes(report: RepoReport) -> list:
    fixes = [dataclass_to_dict(fix) for fix in report.fixes]
    if report.mode == "live":
        return [fix for fix in fixes if fix.get("applied")]
    return [fix for fix in fixes if _is_actionable_fix(fix)]


def _aggregate_blockers(reports: list[RepoReport]) -> list[str]:
    blockers: list[str] = []
    for report in reports:
        candidates = report.top_blockers
        if not candidates and any(check.status == "failed" for check in report.checks):
            candidates = [check.summary or check.name for check in report.checks if check.status == "failed"]
        for blocker in candidates:
            if blocker and blocker not in blockers:
                blockers.append(blocker)
    return blockers[:10]


def _report_to_markdown(report: RepoReport) -> str:
    findings_block = "\n".join(
        f"- {finding.priority} | {finding.title}: {finding.details}" for finding in report.findings
    ) or "- none"
    checks_block = "\n".join(
        f"- {check.status.upper()} | {check.name} | {check.summary}" for check in report.checks
    ) or "- none"
    docs_block = "\n".join(f"- {item}" for item in report.docs_created_or_updated) or "- none"
    fixes = _materialized_fixes(report)
    fixes_block = "\n".join(f"- {fix['description']}" for fix in fixes) or "- none"
    ideas_block = "\n".join(f"- {item}" for item in report.project_ideas) or "- none"
    commits_block = "\n".join(f"- {item}" for item in report.commits) or "- none"
    blockers_block = "\n".join(f"- {item}" for item in report.top_blockers) or "- none"
    actions_block = "\n".join(f"- {item}" for item in report.next_actions) or "- none"
    cleanup_block = "\n".join(
        f"- {item.path} | status={item.git_status.strip() or '??'} | category={item.category} | risk={item.risk} | "
        f"safe_to_clean={'yes' if item.safe_to_clean else 'no'} | gitignore={'yes' if item.gitignore_recommended else 'no'} | "
        f"{item.recommended_action}"
        for item in report.cleanup_proposals
    ) or "- none"
    gitignore_block = "\n".join(f"- {item}" for item in report.gitignore_updates_recommended) or "- none"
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

## {_fixes_section_title(report.mode)}
{fixes_block}

## {_docs_section_title(report.mode)}
{docs_block}

## Preflight Cleanup Proposal
{cleanup_block}

## Gitignore Updates Recommended
{gitignore_block}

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


def build_summary(
    reports: list[RepoReport],
    mode: str,
    telegram_status: str = "not-attempted",
    *,
    active_priorities: list[str] | None = None,
    learned: list[str] | None = None,
    changed: list[str] | None = None,
) -> RunSummary:
    checks_passed = sum(1 for report in reports for check in report.checks if check.status == "passed")
    checks_failed = sum(1 for report in reports for check in report.checks if check.status == "failed")
    commits = [commit for report in reports for commit in report.commits]
    docs = [doc for report in reports for doc in report.docs_created_or_updated]
    blockers = _aggregate_blockers(reports)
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
        active_priorities=active_priorities or [],
        learned=learned or [],
        changed=changed or [],
        telegram_status=telegram_status,
        repo_reports=[_report_payload(report) for report in reports],
    )


def _summary_to_markdown(summary: RunSummary) -> str:
    reports = summary.repo_reports
    repos_block = "\n".join(f"- {item}" for item in summary.repos_scanned) or "- none"
    fixes_block = "\n".join(
        f"- {report['repo_name']}: {fix['description']}"
        for report in reports
        for fix in report.get("fixes", [])
        if (fix.get("applied") if summary.mode == "live" else _is_actionable_fix(fix))
    ) or "- none"
    optimizations_block = "\n".join(
        f"- {report['repo_name']}: {fix['description']}"
        for report in reports
        for fix in report.get("fixes", [])
        if fix.get("applied") and fix.get("category") in {"cleanup", "code"}
    ) or "- none"
    docs_label = "Docs created or updated" if summary.mode == "live" else "Proposed docs updates"
    docs_block = "\n".join(f"- {item}" for item in summary.docs_created_or_updated) or "- none"
    ideas_block = "\n".join(
        f"- {report['repo_name']}: {idea}"
        for report in reports
        for idea in report.get("project_ideas", [])
    ) or "- none"
    blockers_block = "\n".join(f"- {item}" for item in summary.top_blockers) or "- none"
    actions_block = "\n".join(f"- {item}" for item in summary.next_recommended_actions) or "- none"
    priorities_block = "\n".join(f"- {item}" for item in summary.active_priorities) or "- none"
    learned_block = "\n".join(f"- {item}" for item in summary.learned)
    changed_block = "\n".join(f"- {item}" for item in summary.changed)
    calibration_block = ""
    if summary.learned or summary.changed:
        calibration_block = f"""

## I Learned
{learned_block or "- none"}

## I Changed
{changed_block or "- none"}"""
    return f"""# Repo-Chief Run Summary

- Timestamp: {summary.timestamp}
- Mode: {summary.mode}
- Commits made: {len(summary.commits_made)}
- Checks passed: {summary.checks_passed}
- Checks failed: {summary.checks_failed}
- {docs_label}: {len(summary.docs_created_or_updated)}
- Project suggestions: {summary.project_suggestions_count}
- Telegram status: {summary.telegram_status}

## Active Priorities
{priorities_block}

## Repos Scanned
{repos_block}

## {_summary_fixes_title(summary.mode)}
{fixes_block}

## Optimizations
{optimizations_block}

## {_docs_section_title(summary.mode)}
{docs_block}

## Project Suggestions
{ideas_block}

## Top Risks
{blockers_block}

## Recommended Next Actions
{actions_block}
{calibration_block}
"""


def write_summary_files(summary: RunSummary, output_dir: Path) -> tuple[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    markdown_path = output_dir / "latest-summary.md"
    json_path = output_dir / "latest-summary.json"
    markdown_path.write_text(_summary_to_markdown(summary), encoding="utf-8")
    json_path.write_text(json.dumps(_summary_payload(summary), indent=2), encoding="utf-8")
    return str(markdown_path), str(json_path)


__all__ = ["build_summary", "write_repo_report", "write_summary_files"]
