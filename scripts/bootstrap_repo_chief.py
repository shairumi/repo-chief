from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.run_repo_chief import BASE_DIR, OUTPUTS_DIR, REPORTS_DIR, IDEAS_DIR, validate_configs
from scripts.scan_repo import load_repos, resolve_repos_config_path


STARTUP_REPORT = OUTPUTS_DIR / "startup-report.md"


def _ensure_directories() -> list[str]:
    created: list[str] = []
    for path in (OUTPUTS_DIR, REPORTS_DIR, IDEAS_DIR):
        if not path.exists():
            path.mkdir(parents=True, exist_ok=True)
            created.append(str(path.relative_to(BASE_DIR)))
    return created


def _ensure_env_file() -> str:
    env_file = BASE_DIR / ".env"
    example_file = BASE_DIR / ".env.example"
    if env_file.exists():
        return ".env already present"
    shutil.copyfile(example_file, env_file)
    return ".env created from .env.example"


def _run_first_repo_dry_run(configs: list) -> tuple[int | None, str]:
    if not configs:
        return None, "Skipped: no repositories configured."
    first_config = configs[0]
    results, _ = validate_configs([first_config])
    if not results[0]["path_ok"] or not results[0]["git_ok"]:
        return None, f"Skipped: {first_config.name} is not yet validation-ready."
    command = [sys.executable, str(BASE_DIR / "scripts" / "run_repo_chief.py"), "--dry-run", "--repo", first_config.name]
    completed = subprocess.run(command, cwd=str(BASE_DIR), capture_output=True, text=True, shell=False)
    output = (completed.stdout or "") + ("\n" + completed.stderr if completed.stderr else "")
    return completed.returncode, output.strip()


def _write_startup_report(created_dirs: list[str], env_status: str, validation_results: list[dict], dry_run_status: tuple[int | None, str]) -> None:
    validation_block = "\n".join(
        f"- {item['name']}: path={'OK' if item['path_ok'] else 'MISSING'}, git={'OK' if item['git_ok'] else 'MISSING'}, ecosystem={item['ecosystem']}"
        for item in validation_results
    ) or "- none"
    dry_run_code, dry_run_output = dry_run_status
    dry_run_header = "not run" if dry_run_code is None else str(dry_run_code)
    created_block = "\n".join(f"- {item}" for item in created_dirs) or "- none"
    report = f"""# Repo-Chief Startup Report

## Bootstrap Actions
- Environment: {env_status}
- Directories created:
{created_block}

## Configuration Validation
{validation_block}

## First Dry-Run Probe
- Exit code: {dry_run_header}

```text
{dry_run_output or "No dry-run output recorded."}
```
"""
    STARTUP_REPORT.write_text(report, encoding="utf-8")


def main() -> int:
    created_dirs = _ensure_directories()
    env_status = _ensure_env_file()
    configs = load_repos(resolve_repos_config_path(BASE_DIR))
    validation_results, is_valid = validate_configs(configs)
    dry_run_status = _run_first_repo_dry_run(configs)
    _write_startup_report(created_dirs, env_status, validation_results, dry_run_status)
    print(f"startup_report={STARTUP_REPORT}")
    print(f"validation_ok={is_valid}")
    return 0 if is_valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
