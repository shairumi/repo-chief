from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
import sys
from typing import Iterable

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import CheckResult, RepoConfig


TEXT_EXTENSIONS = {".py", ".js", ".ts", ".tsx", ".md", ".txt", ".json", ".yaml", ".yml"}


def _run_command(command: list[str], cwd: Path, timeout: int = 180) -> CheckResult:
    try:
        completed = subprocess.run(
            command,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )
        output = (completed.stdout or "") + ("\n" + completed.stderr if completed.stderr else "")
        status = "passed" if completed.returncode == 0 else "failed"
        return CheckResult(
            name=" ".join(command),
            status=status,
            command=command,
            returncode=completed.returncode,
            summary=f"Command exited with {completed.returncode}",
            output=output.strip(),
        )
    except FileNotFoundError:
        return CheckResult(
            name=" ".join(command),
            status="skipped",
            command=command,
            summary=f"Command not found: {command[0]}",
        )
    except subprocess.TimeoutExpired:
        return CheckResult(
            name=" ".join(command),
            status="failed",
            command=command,
            summary=f"Command timed out after {timeout}s",
        )


def detect_ecosystem(repo_path: Path, configured_hint: str | None = None) -> str:
    if configured_hint and configured_hint != "auto":
        return configured_hint.lower()
    if (repo_path / "pyproject.toml").exists() or (repo_path / "requirements.txt").exists() or (repo_path / "setup.py").exists():
        return "python"
    if (repo_path / "package.json").exists():
        return "node"
    return "generic"


def _load_package_json(repo_path: Path) -> dict:
    package_file = repo_path / "package.json"
    if not package_file.exists():
        return {}
    try:
        return json.loads(package_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _git_status(repo_path: Path) -> CheckResult:
    return _run_command(["git", "status", "--short"], repo_path)


def _git_branch(repo_path: Path) -> CheckResult:
    return _run_command(["git", "branch", "--show-current"], repo_path)


def _readme_check(repo_path: Path) -> CheckResult:
    readme = repo_path / "README.md"
    if not readme.exists():
        return CheckResult(name="readme_presence", status="failed", summary="README.md is missing")
    text = readme.read_text(encoding="utf-8", errors="ignore")
    sections = ["overview", "setup", "usage"]
    missing = [section for section in sections if section not in text.lower()]
    if missing:
        return CheckResult(
            name="readme_quality",
            status="failed",
            summary=f"README exists but is missing sections: {', '.join(missing)}",
        )
    return CheckResult(name="readme_quality", status="passed", summary="README covers overview, setup, and usage")


def _env_example_check(repo_path: Path) -> CheckResult:
    matches = [repo_path / ".env.example", repo_path / ".env.sample", repo_path / "env.example"]
    if any(path.exists() for path in matches):
        return CheckResult(name="env_example", status="passed", summary="Environment example file found")
    return CheckResult(name="env_example", status="failed", summary="No environment example file found")


def _setup_doc_check(repo_path: Path) -> CheckResult:
    quickstart = repo_path / "QUICKSTART.md"
    readme = repo_path / "README.md"
    if quickstart.exists():
        return CheckResult(name="setup_docs", status="passed", summary="QUICKSTART.md found")
    if readme.exists():
        text = readme.read_text(encoding="utf-8", errors="ignore").lower()
        if "install" in text or "setup" in text:
            return CheckResult(name="setup_docs", status="passed", summary="README contains setup guidance")
    return CheckResult(name="setup_docs", status="failed", summary="Setup instructions are missing or incomplete")


def _iter_text_files(repo_path: Path) -> Iterable[Path]:
    for path in repo_path.rglob("*"):
        if not path.is_file():
            continue
        if ".git" in path.parts or "node_modules" in path.parts or "__pycache__" in path.parts:
            continue
        if path.suffix.lower() in TEXT_EXTENSIONS:
            yield path


def _todo_scan(repo_path: Path) -> CheckResult:
    findings: list[str] = []
    pattern = re.compile(r"\b(TODO|FIXME|XXX)\b", re.IGNORECASE)
    for path in _iter_text_files(repo_path):
        try:
            for lineno, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
                if pattern.search(line):
                    findings.append(f"{path.relative_to(repo_path)}:{lineno}: {line.strip()[:120]}")
                    if len(findings) >= 20:
                        break
        except OSError:
            continue
        if len(findings) >= 20:
            break
    if findings:
        return CheckResult(name="todo_scan", status="failed", summary=f"Found {len(findings)} TODO/FIXME markers", output="\n".join(findings))
    return CheckResult(name="todo_scan", status="passed", summary="No TODO/FIXME markers found")


def _python_checks(repo_path: Path, configured_checks: list[str]) -> list[CheckResult]:
    results: list[CheckResult] = []
    if "pytest" in configured_checks or (repo_path / "pytest.ini").exists() or (repo_path / "tests").exists():
        results.append(_run_command(["python", "-m", "pytest"], repo_path))
    if "ruff" in configured_checks or (repo_path / "ruff.toml").exists() or (repo_path / "pyproject.toml").exists():
        results.append(_run_command(["python", "-m", "ruff", "check", "."], repo_path))
    results.append(_run_command(["python", "-m", "compileall", "."], repo_path))
    return results


def _node_checks(repo_path: Path, configured_checks: list[str]) -> list[CheckResult]:
    package = _load_package_json(repo_path)
    scripts = package.get("scripts", {})
    results: list[CheckResult] = []
    for script_name in ("lint", "test", "build"):
        if script_name in configured_checks and script_name in scripts:
            results.append(_run_command(["npm", "run", script_name], repo_path))
    if not results:
        results.append(CheckResult(name="node_checks", status="skipped", summary="No matching npm scripts available"))
    return results


def _generic_checks(repo_path: Path) -> list[CheckResult]:
    return [_git_status(repo_path), _readme_check(repo_path), _env_example_check(repo_path), _setup_doc_check(repo_path), _todo_scan(repo_path)]


def run_repo_checks(config: RepoConfig) -> dict:
    repo_path = config.repo_path
    ecosystem = detect_ecosystem(repo_path, config.ecosystem)
    results: list[CheckResult] = []
    if not repo_path.exists():
        results.append(CheckResult(name="path_exists", status="failed", summary=f"Path does not exist: {repo_path}"))
        return {"ecosystem": ecosystem, "results": results}
    results.extend([_git_branch(repo_path), _git_status(repo_path)])
    if ecosystem == "python":
        results.extend(_python_checks(repo_path, config.checks))
    elif ecosystem == "node":
        results.extend(_node_checks(repo_path, config.checks))
    else:
        results.extend(_generic_checks(repo_path))
    if ecosystem != "generic":
        results.extend([_readme_check(repo_path), _env_example_check(repo_path), _setup_doc_check(repo_path), _todo_scan(repo_path)])
    return {"ecosystem": ecosystem, "results": results}


__all__ = ["detect_ecosystem", "run_repo_checks"]
