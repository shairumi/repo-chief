from __future__ import annotations

import argparse
from dataclasses import replace
import os
from pathlib import Path
import shutil
import subprocess
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import CheckResult, RepoReport
from scripts.apply_fixes import apply_safe_fixes, choose_commit_message, commit_changes, should_commit
from scripts.improvement_state import (
    derive_learning_and_changes,
    ensure_feedback_log,
    ensure_golden_repos,
    ensure_postmortem_log,
    ensure_scorecard,
    ensure_weekly_priorities,
    load_jsonl,
    load_scorecard,
    load_weekly_priorities,
    update_scorecard,
)
from scripts.notify_telegram import send_summary
from scripts.preflight_cleanup import analyze_dirty_worktree, apply_approved_cleanup
from scripts.run_checks import detect_ecosystem
from scripts.scan_repo import derive_top_blockers, load_repos, resolve_repos_config_path, scan_single_repo
from scripts.suggest_projects import build_project_suggestions
from scripts.summarize_results import build_summary, write_repo_report, write_summary_files


BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUTS_DIR = BASE_DIR / "outputs"
REPORTS_DIR = OUTPUTS_DIR / "repo-reports"
IDEAS_DIR = OUTPUTS_DIR / "project-ideas"
REQUIRED_DIRS = [OUTPUTS_DIR, REPORTS_DIR, IDEAS_DIR]
CONFIG_DIR = BASE_DIR / "config"
WEEKLY_PRIORITIES_PATH = CONFIG_DIR / "weekly_priorities.json"
GOLDEN_REPOS_PATH = CONFIG_DIR / "golden_repos.json"
FEEDBACK_LOG_PATH = OUTPUTS_DIR / "operator-feedback.jsonl"
POSTMORTEMS_PATH = OUTPUTS_DIR / "postmortems.jsonl"
SCORECARD_JSON_PATH = OUTPUTS_DIR / "scorecard.json"
SCORECARD_MD_PATH = OUTPUTS_DIR / "scorecard.md"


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


def _ensure_output_dirs() -> None:
    for path in REQUIRED_DIRS:
        path.mkdir(parents=True, exist_ok=True)
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    ensure_weekly_priorities(WEEKLY_PRIORITIES_PATH)
    ensure_golden_repos(GOLDEN_REPOS_PATH)
    ensure_feedback_log(FEEDBACK_LOG_PATH)
    ensure_postmortem_log(POSTMORTEMS_PATH)
    ensure_scorecard(SCORECARD_JSON_PATH)


def _cleanup_transient_check_artifacts(repo_path: Path) -> None:
    for cache_dir in repo_path.rglob("__pycache__"):
        if cache_dir.is_dir():
            shutil.rmtree(cache_dir, ignore_errors=True)
    for compiled in repo_path.rglob("*.py[co]"):
        if compiled.is_file():
            compiled.unlink(missing_ok=True)


def _record_cleanup_proposals(report: RepoReport, proposals, gitignore_patterns: list[str]) -> None:
    report.cleanup_proposals = proposals
    report.gitignore_updates_recommended = gitignore_patterns


def _append_preflight_blocker(report: RepoReport, message: str) -> None:
    if message not in report.top_blockers:
        report.top_blockers.insert(0, message)
    if message not in report.warnings:
        report.warnings.append(message)


def _append_preflight_action(report: RepoReport, action: str) -> None:
    if action not in report.next_actions:
        report.next_actions.insert(0, action)


def _append_preflight_check(report: RepoReport, status: str, summary: str) -> None:
    report.checks.append(
        CheckResult(
            name="preflight_cleanliness",
            status=status,
            summary=summary,
        )
    )


def _is_cleanup_gitignore_proposal(proposal) -> bool:
    return proposal.path == ".gitignore"


def _handle_dirty_preflight(config, report: RepoReport, approve_cleanup: bool, live_mode: bool) -> bool:
    proposals, gitignore_patterns = analyze_dirty_worktree(config.repo_path)
    if not proposals:
        return True

    _record_cleanup_proposals(report, proposals, gitignore_patterns)
    blocking_count = sum(1 for proposal in proposals if not proposal.safe_to_clean)
    safe_count = sum(1 for proposal in proposals if proposal.safe_to_clean)
    summary = (
        f"Preflight cleanup proposal: {len(proposals)} dirty item(s), "
        f"{safe_count} safe cleanup candidate(s), {blocking_count} manual-review item(s)."
    )
    _append_preflight_blocker(report, summary)

    if gitignore_patterns:
        _append_preflight_action(
            report,
            f"Consider adding ignore patterns: {', '.join(gitignore_patterns)}.",
        )

    if not live_mode:
        _append_preflight_action(
            report,
            "Review the preflight cleanup proposal before any future live-mode run.",
        )
        return True

    if not approve_cleanup:
        _append_preflight_check(report, "failed", summary)
        if safe_count > 0:
            _append_preflight_action(
                report,
                "Re-run live mode with --approve-cleanup to remove only the safe cleanup candidates.",
            )
        else:
            _append_preflight_action(
                report,
                "Repo-Chief cannot safely auto-clean this dirty state; manually review the modified or untracked source files before rerunning live mode.",
            )
        return False

    changed = apply_approved_cleanup(config.repo_path, proposals, gitignore_patterns)
    if changed:
        report.warnings.append(
            f"Approved preflight cleanup changed {len(changed)} path(s)."
        )

    refreshed, refreshed_patterns = analyze_dirty_worktree(config.repo_path)
    non_gitignore_refresh = [proposal for proposal in refreshed if not _is_cleanup_gitignore_proposal(proposal)]
    if refreshed and not non_gitignore_refresh and gitignore_patterns:
        _record_cleanup_proposals(report, [], [])
        report.warnings.append(
            "Approved cleanup updated .gitignore; auto-commit safety may still require a clean manual review before committing."
        )
        return True

    _record_cleanup_proposals(report, refreshed, refreshed_patterns)
    if refreshed:
        _append_preflight_check(
            report,
            "failed",
            f"Preflight cleanup incomplete: {len(refreshed)} dirty item(s) remain after approved safe cleanup.",
        )
        _append_preflight_blocker(
            report,
            f"Preflight cleanup incomplete: {len(refreshed)} dirty item(s) remain after approved safe cleanup.",
        )
        _append_preflight_action(
            report,
            "Resolve the remaining non-safe dirty items manually before live mode can continue.",
        )
        return False

    return True


def _run_git(args: list[str], repo_path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=str(repo_path), capture_output=True, text=True, shell=False)


def _is_git_repo(repo_path: Path) -> bool:
    if not repo_path.exists():
        return False
    probe = _run_git(["git", "rev-parse", "--is-inside-work-tree"], repo_path)
    return probe.returncode == 0 and probe.stdout.strip() == "true"


def _validate_repo_config(config) -> dict:
    repo_path = config.repo_path
    path_ok = repo_path.exists()
    git_ok = _is_git_repo(repo_path) if path_ok else False
    detected = detect_ecosystem(repo_path, config.ecosystem) if path_ok else "unknown"
    checks_display = ", ".join(config.checks) if config.checks else "none"
    return {
        "name": config.name,
        "path_ok": path_ok,
        "git_ok": git_ok,
        "ecosystem": detected,
        "checks": checks_display,
    }


def validate_configs(configs: list) -> tuple[list[dict], bool]:
    results = [_validate_repo_config(config) for config in configs]
    is_valid = all(item["path_ok"] and item["git_ok"] for item in results)
    return results, is_valid


def _print_validation_report(results: list[dict]) -> None:
    print("Repo-Chief Validation")
    print()
    for item in results:
        print(item["name"])
        print(f"  path: {'OK' if item['path_ok'] else 'MISSING'}")
        print(f"  git repo: {'OK' if item['git_ok'] else 'MISSING'}")
        print(f"  ecosystem: {item['ecosystem']}")
        print(f"  checks configured: {item['checks']}")
        print()


def _ensure_maintenance_branch(config, report: RepoReport):
    if not config.allow_auto_commit:
        return config
    repo_path = config.repo_path
    status = _run_git(["git", "status", "--short"], repo_path)
    if status.returncode != 0:
        report.warnings.append(f"Auto-commit disabled: {status.stderr.strip() or 'git status failed'}")
        return replace(config, allow_auto_commit=False, allow_auto_fix=False)
    if status.stdout.strip():
        report.warnings.append("Auto-commit disabled: repository working tree must be clean before Repo-Chief starts.")
        return replace(config, allow_auto_commit=False, allow_auto_fix=False)

    branch_result = _run_git(["git", "branch", "--show-current"], repo_path)
    if branch_result.returncode != 0:
        report.warnings.append(f"Auto-commit disabled: {branch_result.stderr.strip() or 'git branch check failed'}")
        return replace(config, allow_auto_commit=False, allow_auto_fix=False)

    current_branch = branch_result.stdout.strip()
    maintenance_branch = config.maintenance_branch or "repo-chief-maintenance"
    if current_branch == config.default_branch:
        exists = _run_git(["git", "rev-parse", "--verify", maintenance_branch], repo_path)
        checkout_cmd = ["git", "checkout", maintenance_branch] if exists.returncode == 0 else ["git", "checkout", "-b", maintenance_branch]
        checkout = _run_git(checkout_cmd, repo_path)
        if checkout.returncode != 0:
            report.warnings.append(
                f"Auto-commit disabled: unable to switch to maintenance branch {maintenance_branch}: "
                f"{checkout.stderr.strip() or checkout.stdout.strip() or 'git checkout failed'}"
            )
            return replace(config, allow_auto_commit=False, allow_auto_fix=False)
        report.warnings.append(f"Auto-commit safety guard switched {config.name} to branch {maintenance_branch}.")
        report.git_branch = maintenance_branch
        return config

    if current_branch != maintenance_branch:
        report.warnings.append(
            f"Auto-commit disabled: current branch is {current_branch or 'unknown'}; "
            f"automated commits must run on {maintenance_branch}."
        )
        return replace(config, allow_auto_commit=False, allow_auto_fix=False)

    report.git_branch = maintenance_branch
    return config


def _process_repo(config, mode: str) -> RepoReport:
    live_mode = mode == "live"
    report = scan_single_repo(config)
    if report.accessible:
        _cleanup_transient_check_artifacts(config.repo_path)
    report.mode = mode
    if report.accessible and not _handle_dirty_preflight(config, report, getattr(config, "approve_cleanup", False), live_mode):
        return report
    effective_config = config
    if report.accessible and live_mode and config.allow_auto_commit:
        effective_config = _ensure_maintenance_branch(config, report)
    if report.accessible:
        fix_actions = apply_safe_fixes(effective_config, report.findings, config.repo_path, live_mode)
        report.fixes.extend(fix_actions)
        report.docs_created_or_updated.extend(
            sorted({Path(path).name for action in fix_actions if action.category == "docs" for path in action.files_changed})
        )
    report.project_ideas.extend(build_project_suggestions(config, report, IDEAS_DIR))
    if report.accessible and live_mode and any(action.applied for action in report.fixes):
        post_scan = scan_single_repo(config)
        _cleanup_transient_check_artifacts(config.repo_path)
        post_scan.mode = mode
        report.checks = post_scan.checks
        report.findings = post_scan.findings
        report.top_blockers = post_scan.top_blockers
        report.next_actions = post_scan.next_actions
    elif not report.top_blockers:
        report.top_blockers = derive_top_blockers(report.findings, report.checks)

    commit_ok, reason = should_commit(live_mode, effective_config, report.checks)
    if commit_ok:
        message = choose_commit_message(effective_config.name, report.findings)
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
    parser.add_argument("--repo", help="Run against a single named repo from the active repo config file.")
    parser.add_argument("--all", action="store_true", help="Run against all configured repos.")
    parser.add_argument("--max-repos", type=int, help="Maximum repos to process this run.")
    parser.add_argument("--validate-config", action="store_true", help="Validate repo paths and git repositories from the active repo config file.")
    parser.add_argument("--approve-cleanup", action="store_true", help="Allow live mode to remove only safe transient artifacts from dirty repositories.")
    return parser.parse_args()


def _match_repo_configs(configs: list, repo_name: str) -> list:
    requested = repo_name.casefold()
    return [config for config in configs if config.name.casefold() == requested]


def assess_live_readiness(config) -> tuple[RepoReport, bool]:
    report = scan_single_repo(config)
    if report.accessible:
        _cleanup_transient_check_artifacts(config.repo_path)
    report.mode = "live"
    ready = True
    if report.accessible:
        ready = _handle_dirty_preflight(config, report, False, True)
        report.fixes.extend(apply_safe_fixes(config, report.findings, config.repo_path, False))
        report.docs_created_or_updated.extend(
            sorted(
                {
                    Path(path).name
                    for action in report.fixes
                    if action.category == "docs"
                    for path in action.files_changed
                }
            )
        )
    if not report.top_blockers:
        report.top_blockers = derive_top_blockers(report.findings, report.checks)
    return report, ready


def run_repo_chief(
    *,
    mode: str,
    repo_name: str | None = None,
    run_all: bool = False,
    max_repos: int | None = None,
    approve_cleanup: bool = False,
    send_telegram_summary: bool = True,
) -> tuple:
    _load_env_file()
    _ensure_output_dirs()
    configs = load_repos(resolve_repos_config_path(BASE_DIR))
    if repo_name:
        matched_configs = _match_repo_configs(configs, repo_name)
        if not matched_configs:
            available = ", ".join(config.name for config in configs) or "none"
            raise ValueError(
                f"No configured repository matched '--repo {repo_name}'. Available repos: {available}"
            )
        configs = matched_configs
    elif not run_all and configs:
        configs = configs[:1]
    max_repos = max_repos or int(os.getenv("REPO_CHIEF_MAX_REPOS_PER_RUN", "3"))
    configs = configs[:max_repos]
    for config in configs:
        setattr(config, "approve_cleanup", approve_cleanup)

    reports: list[RepoReport] = []
    for config in configs:
        report = _process_repo(config, mode)
        reports.append(report)
        write_repo_report(report, REPORTS_DIR)

    priorities = load_weekly_priorities(WEEKLY_PRIORITIES_PATH)
    feedback_entries = load_jsonl(FEEDBACK_LOG_PATH)
    postmortems = load_jsonl(POSTMORTEMS_PATH)
    scorecard = load_scorecard(SCORECARD_JSON_PATH)
    learned, changed = derive_learning_and_changes(
        scorecard=scorecard,
        feedback_entries=feedback_entries,
        postmortems=postmortems,
        priorities=priorities,
    )
    summary = build_summary(
        reports,
        mode,
        active_priorities=priorities.get("active_priorities", []),
        learned=learned,
        changed=changed,
    )
    summary_md_path, summary_json_path = write_summary_files(summary, OUTPUTS_DIR)
    if send_telegram_summary:
        summary_markdown = Path(summary_md_path).read_text(encoding="utf-8")
        telegram_result = send_summary(_render_telegram_message(summary_markdown))
        summary.telegram_status = telegram_result["status"]
        summary_md_path, summary_json_path = write_summary_files(summary, OUTPUTS_DIR)
    blocked_live_run = mode == "live" and any(report.cleanup_proposals for report in reports)
    update_scorecard(
        SCORECARD_JSON_PATH,
        SCORECARD_MD_PATH,
        summary=summary,
        reports=reports,
        feedback_entries=feedback_entries,
        postmortems=postmortems,
        priorities=priorities,
        blocked_live_run=blocked_live_run,
    )
    paths = {
        "summary_markdown": str(summary_md_path),
        "summary_json": str(summary_json_path),
        "reports_dir": str(REPORTS_DIR),
        "ideas_dir": str(IDEAS_DIR),
        "scorecard_json": str(SCORECARD_JSON_PATH),
        "scorecard_markdown": str(SCORECARD_MD_PATH),
        "feedback_log": str(FEEDBACK_LOG_PATH),
        "postmortems": str(POSTMORTEMS_PATH),
        "weekly_priorities": str(WEEKLY_PRIORITIES_PATH),
        "golden_repos": str(GOLDEN_REPOS_PATH),
    }
    return summary, reports, paths


def main() -> int:
    args = parse_args()
    mode = _select_mode(args)
    _load_env_file()
    _ensure_output_dirs()
    configs = load_repos(resolve_repos_config_path(BASE_DIR))
    if args.validate_config:
        results, is_valid = validate_configs(configs)
        _print_validation_report(results)
        return 0 if is_valid else 1
    try:
        summary, _reports, _paths = run_repo_chief(
            mode=mode,
            repo_name=args.repo,
            run_all=args.all,
            max_repos=args.max_repos,
            approve_cleanup=args.approve_cleanup,
            send_telegram_summary=True,
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(f"mode={mode}")
    print(f"repos_scanned={len(summary.repos_scanned)}")
    print(f"checks_passed={summary.checks_passed}")
    print(f"checks_failed={summary.checks_failed}")
    print(f"commits_made={len(summary.commits_made)}")
    print(f"telegram_status={summary.telegram_status}")
    return 0 if summary.checks_failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
