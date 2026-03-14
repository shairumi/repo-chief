from __future__ import annotations

import argparse
from dataclasses import replace
import os
from pathlib import Path
import subprocess
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import RepoReport
from scripts.apply_fixes import apply_safe_fixes, choose_commit_message, commit_changes, should_commit
from scripts.notify_telegram import send_summary
from scripts.run_checks import detect_ecosystem
from scripts.scan_repo import derive_top_blockers, load_repos, scan_single_repo
from scripts.suggest_projects import build_project_suggestions
from scripts.summarize_results import build_summary, write_repo_report, write_summary_files


BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUTS_DIR = BASE_DIR / "outputs"
REPORTS_DIR = OUTPUTS_DIR / "repo-reports"
IDEAS_DIR = OUTPUTS_DIR / "project-ideas"
REQUIRED_DIRS = [OUTPUTS_DIR, REPORTS_DIR, IDEAS_DIR]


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
    report.mode = mode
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
    parser.add_argument("--repo", help="Run against a single named repo from repos.json.")
    parser.add_argument("--all", action="store_true", help="Run against all configured repos.")
    parser.add_argument("--max-repos", type=int, help="Maximum repos to process this run.")
    parser.add_argument("--validate-config", action="store_true", help="Validate repo paths and git repositories from repos.json.")
    return parser.parse_args()


def _match_repo_configs(configs: list, repo_name: str) -> list:
    requested = repo_name.casefold()
    return [config for config in configs if config.name.casefold() == requested]


def main() -> int:
    _load_env_file()
    _ensure_output_dirs()
    args = parse_args()
    mode = _select_mode(args)
    configs = load_repos(BASE_DIR / "repos.json")
    if args.validate_config:
        results, is_valid = validate_configs(configs)
        _print_validation_report(results)
        return 0 if is_valid else 1
    if args.repo:
        matched_configs = _match_repo_configs(configs, args.repo)
        if not matched_configs:
            available = ", ".join(config.name for config in configs) or "none"
            print(
                f"No configured repository matched '--repo {args.repo}'. Available repos: {available}",
                file=sys.stderr,
            )
            return 1
        configs = matched_configs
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
