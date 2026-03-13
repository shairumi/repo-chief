from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import RepoReport
from scripts.apply_fixes import apply_safe_fixes, choose_commit_message, commit_changes, should_commit
from scripts.notify_telegram import send_summary
from scripts.scan_repo import load_repos, scan_single_repo
from scripts.suggest_projects import build_project_suggestions
from scripts.summarize_results import build_summary, write_repo_report, write_summary_files


BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUTS_DIR = BASE_DIR / "outputs"
REPORTS_DIR = OUTPUTS_DIR / "repo-reports"
IDEAS_DIR = OUTPUTS_DIR / "project-ideas"


def _load_env_file() -> None:
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line or line.strip().startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def _select_mode(args: argparse.Namespace) -> str:
    if args.live:
        return "live"
    if args.dry_run:
        return "dry-run"
    return os.getenv("REPO_CHIEF_MODE", "dry-run")


def _render_telegram_message(summary_markdown: str) -> str:
    lines: list[str] = []
    for line in summary_markdown.splitlines():
        if line.startswith("# "):
            lines.append(line[2:])
        elif line.startswith("## "):
            lines.append(line[3:] + ":")
        else:
            lines.append(line)
    return "\n".join(lines).strip()


def _process_repo(config, mode: str) -> RepoReport:
    live_mode = mode == "live"
    report = scan_single_repo(config)
    if report.accessible:
        fix_actions = apply_safe_fixes(config, report.findings, config.repo_path, live_mode)
        report.fixes.extend(fix_actions)
        report.docs_created_or_updated.extend(
            sorted({Path(path).name for action in fix_actions if action.category == "docs" for path in action.files_changed})
        )
    report.project_ideas.extend(build_project_suggestions(config, report, IDEAS_DIR))
    if report.accessible and live_mode and any(action.applied for action in report.fixes):
        post_scan = scan_single_repo(config)
        report.checks = post_scan.checks
        report.findings = post_scan.findings
        report.top_blockers = post_scan.top_blockers
        report.next_actions = post_scan.next_actions

    commit_ok, reason = should_commit(live_mode, config, report.checks)
    if commit_ok:
        message = choose_commit_message(config.name, report.findings)
        committed, detail = commit_changes(config.repo_path, message)
        if committed:
            report.commits.append(message)
        else:
            report.warnings.append(f"Commit skipped: {detail}")
    else:
        proposed = choose_commit_message(config.name, report.findings)
        if reason:
            report.warnings.append(f"Commit skipped: {reason}")
        if not live_mode:
            report.warnings.append(f"Proposed commit message: {proposed}")
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Repo-Chief local maintenance agent")
    parser.add_argument("--dry-run", action="store_true", help="Run without modifying repositories.")
    parser.add_argument("--live", action="store_true", help="Apply safe changes and allow local commits.")
    parser.add_argument("--repo", help="Run against a single named repo from repos.json.")
    parser.add_argument("--all", action="store_true", help="Run against all configured repos.")
    parser.add_argument("--max-repos", type=int, help="Maximum repos to process this run.")
    return parser.parse_args()


def main() -> int:
    _load_env_file()
    args = parse_args()
    mode = _select_mode(args)
    configs = load_repos(BASE_DIR / "repos.json")
    if args.repo:
        configs = [config for config in configs if config.name == args.repo]
    elif not args.all and configs:
        configs = configs[:1]
    max_repos = args.max_repos or int(os.getenv("REPO_CHIEF_MAX_REPOS_PER_RUN", "3"))
    configs = configs[:max_repos]

    reports: list[RepoReport] = []
    for config in configs:
        report = _process_repo(config, mode)
        reports.append(report)
        write_repo_report(report, REPORTS_DIR)

    summary = build_summary(reports, mode)
    summary_md_path, _ = write_summary_files(summary, OUTPUTS_DIR)
    summary_markdown = Path(summary_md_path).read_text(encoding="utf-8")
    telegram_result = send_summary(_render_telegram_message(summary_markdown))
    summary.telegram_status = telegram_result["status"]
    write_summary_files(summary, OUTPUTS_DIR)

    print(f"mode={mode}")
    print(f"repos_scanned={len(summary.repos_scanned)}")
    print(f"checks_passed={summary.checks_passed}")
    print(f"checks_failed={summary.checks_failed}")
    print(f"commits_made={len(summary.commits_made)}")
    print(f"telegram_status={summary.telegram_status}")
    return 0 if summary.checks_failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
