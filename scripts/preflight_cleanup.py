from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import CleanupProposal


SAFE_CACHE_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
SAFE_TEMP_DIRS = {"tmp", "temp"}
SAFE_TEMP_FILES = {".coverage", "coverage.xml"}
SAFE_TEMP_SUFFIXES = {".pyc", ".pyo", ".tmp", ".temp", ".log", ".cache"}
LOCKFILES = {"package-lock.json", "pnpm-lock.yaml", "yarn.lock", "poetry.lock", "uv.lock", "Pipfile.lock"}
SOURCE_SUFFIXES = {".py", ".js", ".ts", ".tsx", ".jsx", ".json", ".yaml", ".yml", ".md", ".toml", ".css", ".html"}
BUILD_DIRS = {"dist", "build", "out", "coverage"}
PROTECTED_ENV_NAMES = {".env", ".env.local", ".env.production", ".env.development", ".env.test"}


def _run_git(args: list[str], repo_path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=str(repo_path), capture_output=True, text=True, shell=False)


def _tracked_gitignore_patterns(repo_path: Path) -> set[str]:
    gitignore = repo_path / ".gitignore"
    if not gitignore.exists():
        return set()
    return {
        line.strip()
        for line in gitignore.read_text(encoding="utf-8", errors="ignore").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }


def _parse_status_line(line: str) -> tuple[str, str]:
    status = line[:2]
    path = line[3:].strip()
    if " -> " in path:
        path = path.split(" -> ", 1)[1].strip()
    return status, path


def _matches_any_dir(parts: tuple[str, ...], candidates: set[str]) -> bool:
    return any(part.lower() in {item.lower() for item in candidates} for part in parts)


def _classify_dirty_path(path_text: str, status: str) -> tuple[str, str, str, bool]:
    path = Path(path_text)
    parts = tuple(part for part in path.parts if part not in {".", ""})
    name = path.name
    lower_name = name.lower()
    suffix = path.suffix.lower()
    lowered_parts = tuple(part.lower() for part in parts)

    if _matches_any_dir(parts, SAFE_CACHE_DIRS) or suffix in {".pyc", ".pyo"}:
        return ("transient cache artifacts", "low", "Remove transient cache artifacts.", True)
    if lower_name in SAFE_TEMP_FILES or suffix in SAFE_TEMP_SUFFIXES or _matches_any_dir(parts, SAFE_TEMP_DIRS):
        return ("logs/temp files", "low", "Remove transient log or temp files.", True)
    if any(part in BUILD_DIRS for part in lowered_parts):
        return ("build artifacts", "medium", "Review build outputs manually before cleanup.", False)
    if lower_name in PROTECTED_ENV_NAMES or lower_name.startswith(".env."):
        return ("unknown/ambiguous files", "high", "Do not auto-clean environment files; review manually.", False)
    if name in LOCKFILES:
        return ("unknown/ambiguous files", "high", "Do not auto-clean lockfiles; review manually.", False)
    if suffix == ".ipynb":
        return ("unknown/ambiguous files", "high", "Do not auto-clean notebooks; review manually.", False)
    if any(part in {"migrations", "migration", "alembic", "versions"} for part in lowered_parts):
        return ("unknown/ambiguous files", "high", "Do not auto-clean migration files; review manually.", False)
    if status.strip() and status.strip() != "??":
        return ("modified source files", "high", "Manual review required for tracked modifications.", False)
    if suffix in SOURCE_SUFFIXES:
        return ("modified source files", "high", "Manual review required for source-like files.", False)
    return ("unknown/ambiguous files", "high", "Manual review required before cleanup.", False)


def cleanup_ignore_pattern(path_text: str) -> str | None:
    path = Path(path_text)
    parts = tuple(part.lower() for part in path.parts)
    name = path.name.lower()
    suffix = path.suffix.lower()
    if "__pycache__" in parts:
        return "__pycache__/"
    if suffix in {".pyc", ".pyo"}:
        return "*.py[cod]"
    if ".pytest_cache" in parts:
        return ".pytest_cache/"
    if ".mypy_cache" in parts:
        return ".mypy_cache/"
    if ".ruff_cache" in parts:
        return ".ruff_cache/"
    if name == ".coverage":
        return ".coverage"
    if suffix == ".log":
        return "*.log"
    if suffix in {".tmp", ".temp"}:
        return "*.tmp"
    if "tmp" in parts:
        return "tmp/"
    if "temp" in parts:
        return "temp/"
    return None


def analyze_dirty_worktree(repo_path: Path) -> tuple[list[CleanupProposal], list[str]]:
    probe = _run_git(["git", "status", "--short", "--untracked-files=all"], repo_path)
    if probe.returncode != 0:
        return [], []

    gitignore_entries = _tracked_gitignore_patterns(repo_path)
    proposals: list[CleanupProposal] = []
    patterns: list[str] = []
    for raw_line in probe.stdout.splitlines():
        if not raw_line.strip():
            continue
        status, path_text = _parse_status_line(raw_line)
        category, risk, action, safe_to_clean = _classify_dirty_path(path_text, status)
        pattern = cleanup_ignore_pattern(path_text) if safe_to_clean and status == "??" else None
        recommend_ignore = bool(pattern and pattern not in gitignore_entries and pattern not in patterns)
        if recommend_ignore:
            patterns.append(pattern)
        proposals.append(
            CleanupProposal(
                path=path_text,
                git_status=status,
                category=category,
                risk=risk,
                recommended_action=action,
                safe_to_clean=safe_to_clean,
                gitignore_recommended=recommend_ignore,
            )
        )
    return proposals, patterns


def apply_approved_cleanup(repo_path: Path, proposals: list[CleanupProposal], gitignore_patterns: list[str]) -> list[str]:
    changed: list[str] = []
    seen: set[str] = set()
    for proposal in proposals:
        if not proposal.safe_to_clean:
            continue
        target = repo_path / proposal.path
        if str(target) in seen or not target.exists():
            continue
        seen.add(str(target))
        if target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
        else:
            target.unlink(missing_ok=True)
            for parent in target.parents:
                if parent == repo_path:
                    break
                if parent.name.lower() not in SAFE_CACHE_DIRS | SAFE_TEMP_DIRS:
                    continue
                try:
                    parent.rmdir()
                    changed.append(str(parent))
                except OSError:
                    break
        changed.append(str(target))

    if gitignore_patterns:
        gitignore = repo_path / ".gitignore"
        existing = []
        if gitignore.exists():
            existing = gitignore.read_text(encoding="utf-8", errors="ignore").splitlines()
        content = list(existing)
        if content and content[-1].strip():
            content.append("")
        marker_written = "# Repo-Chief preflight cleanup ignores"
        if marker_written not in content:
            content.append(marker_written)
        for pattern in gitignore_patterns:
            if pattern not in content:
                content.append(pattern)
        gitignore.write_text("\n".join(content).rstrip() + "\n", encoding="utf-8")
        changed.append(str(gitignore))
    return changed


__all__ = ["analyze_dirty_worktree", "apply_approved_cleanup", "cleanup_ignore_pattern"]
