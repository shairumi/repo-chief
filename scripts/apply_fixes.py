from __future__ import annotations

import re
import subprocess
from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import CheckResult, Finding, FixAction, RepoConfig
from scripts.generate_docs import generate_missing_docs, improve_readme


SAFE_SKIP_PARTS = {".git", "node_modules", "__pycache__", ".venv", "venv"}
TEXT_SUFFIXES = {".py", ".md", ".txt", ".js", ".ts", ".tsx"}


def commit_prefix_for_priority(priority: str) -> str:
    return {
        "P1": "fix",
        "P2": "perf",
        "P3": "docs",
    }.get(priority, "chore")


def highest_priority(findings: list[Finding]) -> str:
    order = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}
    ranked = sorted((finding.priority for finding in findings), key=lambda item: order.get(item, 99))
    return ranked[0] if ranked else "P4"


def choose_commit_message(repo_name: str, findings: list[Finding]) -> str:
    highest = highest_priority(findings)
    prefix = commit_prefix_for_priority(highest)
    verbs = {
        "fix": "resolve import/runtime issues in",
        "perf": "simplify safe maintenance paths in",
        "docs": "add setup and architecture docs for",
        "chore": "update maintenance artifacts for",
    }
    return f"{prefix}: {verbs[prefix]} {repo_name}"


def _run_git(args: list[str], repo_path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=str(repo_path), capture_output=True, text=True, shell=False)


def _fix_trivial_python_imports(repo_path: Path, live_mode: bool) -> list[FixAction]:
    actions: list[FixAction] = []
    pattern = re.compile(r"^import\s+([A-Z][A-Za-z0-9_]+)\s*$", re.MULTILINE)
    for path in repo_path.rglob("*.py"):
        if any(part in SAFE_SKIP_PARTS for part in path.parts):
            continue
        original = path.read_text(encoding="utf-8", errors="ignore")
        updated = pattern.sub(lambda m: f"import {m.group(1).lower()}", original)
        if updated != original:
            if live_mode:
                path.write_text(updated, encoding="utf-8")
            actions.append(
                FixAction(
                    category="code",
                    description=(
                        f"Normalized obvious import casing in {path.name}"
                        if live_mode
                        else f"Proposed normalizing obvious import casing in {path.name}"
                    ),
                    files_changed=[str(path)],
                    commit_prefix="fix",
                    applied=live_mode,
                )
            )
    return actions


def _trim_trailing_whitespace(repo_path: Path, live_mode: bool) -> list[FixAction]:
    changed_files: list[str] = []
    for path in repo_path.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if any(part in SAFE_SKIP_PARTS for part in path.parts):
            continue
        original = path.read_text(encoding="utf-8", errors="ignore")
        lines = original.splitlines()
        updated = "\n".join(line.rstrip() for line in lines)
        if original.endswith("\n"):
            updated += "\n"
        if updated != original:
            if live_mode:
                path.write_text(updated, encoding="utf-8")
            changed_files.append(str(path))
    if not changed_files:
        return []
    return [
        FixAction(
            category="cleanup",
            description=(
                "Trimmed trailing whitespace in text files"
                if live_mode
                else "Proposed trimming trailing whitespace in text files"
            ),
            files_changed=changed_files,
            commit_prefix="perf",
            applied=live_mode,
        )
    ]


def apply_safe_fixes(config: RepoConfig, findings: list[Finding], repo_path: Path, live_mode: bool) -> list[FixAction]:
    if not config.allow_auto_fix:
        return [FixAction(category="policy", description="Auto-fix disabled by config", skipped_reason="allow_auto_fix=false")]

    actions: list[FixAction] = []
    actions.extend(_fix_trivial_python_imports(repo_path, live_mode))
    actions.extend(_trim_trailing_whitespace(repo_path, live_mode))

    doc_changes = sorted(set(improve_readme(config, repo_path, live_mode) + generate_missing_docs(config, repo_path, config.docs_expected, live_mode)))
    if doc_changes:
        actions.append(
            FixAction(
                category="docs",
                description=(
                    "Generated or improved repository docs/config artifacts"
                    if live_mode
                    else "Proposed documentation/config improvements"
                ),
                files_changed=[str(repo_path / item) for item in doc_changes],
                commit_prefix="docs",
                applied=live_mode,
            )
        )
    if not actions:
        return [FixAction(category="noop", description="No safe fixes identified", skipped_reason="nothing-to-change")]
    return actions


def should_commit(live_mode: bool, config: RepoConfig, post_checks: list[CheckResult]) -> tuple[bool, str]:
    if not live_mode:
        return False, "dry-run mode"
    if not config.allow_auto_commit:
        return False, "allow_auto_commit=false"
    failed = [check for check in post_checks if check.status == "failed"]
    if failed:
        return False, f"checks failed: {', '.join(check.name for check in failed[:3])}"
    return True, ""


def commit_changes(repo_path: Path, message: str) -> tuple[bool, str]:
    status = _run_git(["git", "status", "--short"], repo_path)
    if status.returncode != 0:
        return False, status.stderr.strip() or "git status failed"
    if not status.stdout.strip():
        return False, "no file changes"
    changed_files = {
        line[3:].strip()
        for line in status.stdout.splitlines()
        if len(line) >= 4 and line[3:].strip()
    }
    if len(changed_files) > 20:
        return False, "Large change set detected. Manual review required."
    add_result = _run_git(["git", "add", "-A"], repo_path)
    if add_result.returncode != 0:
        return False, add_result.stderr.strip() or "git add failed"
    commit_result = _run_git(["git", "commit", "-m", message], repo_path)
    if commit_result.returncode != 0:
        return False, commit_result.stderr.strip() or commit_result.stdout.strip() or "git commit failed"
    return True, commit_result.stdout.strip()


__all__ = [
    "apply_safe_fixes",
    "choose_commit_message",
    "commit_changes",
    "commit_prefix_for_priority",
    "highest_priority",
    "should_commit",
]
