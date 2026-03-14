from __future__ import annotations

import re
from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import RepoConfig


TEMPLATES = {
    "README.md": "README_TEMPLATE.md",
    "QUICKSTART.md": "QUICKSTART_TEMPLATE.md",
    "CONTRIBUTING.md": "CONTRIBUTING_TEMPLATE.md",
    "ARCHITECTURE.md": "ARCHITECTURE_TEMPLATE.md",
}
ENV_EXAMPLE_CANDIDATES = (".env.example", ".env.sample", "env.example")
DISCOVERY_SUFFIXES = {".py", ".js", ".ts", ".tsx", ".md", ".txt", ".json", ".yaml", ".yml"}
SKIP_PARTS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}


def template_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "templates"


def load_template(template_name: str) -> str:
    return (template_dir() / template_name).read_text(encoding="utf-8")


def assess_readme_completeness(repo_path: Path) -> dict:
    readme = repo_path / "README.md"
    if not readme.exists():
        return {"exists": False, "missing_sections": ["overview", "setup", "usage"]}
    text = readme.read_text(encoding="utf-8", errors="ignore").lower()
    required = ["overview", "setup", "usage"]
    missing = [section for section in required if section not in text]
    return {"exists": True, "missing_sections": missing}


def _guess_overview(config: RepoConfig) -> dict[str, str]:
    repo_name = config.name
    ecosystem = config.ecosystem
    return {
        "repo_name": repo_name,
        "overview": f"{repo_name} is a {ecosystem} project maintained with Repo-Chief support.",
        "purpose": "Document the repo purpose, core workflow, and operator expectations.",
        "ecosystem": ecosystem,
        "default_branch": config.default_branch,
        "maintenance_mode": "local-first, bounded automation",
        "usage": "Describe the main commands, entrypoints, and expected outputs.",
        "development_workflow": "Run checks locally, make small changes, update docs, and validate before committing.",
        "project_structure": "List the important source folders, scripts, and supporting assets in this repo.",
        "configuration": "Document env vars, config files, and secrets handling expectations without exposing real secrets.",
        "quality_checks": "List the lint, test, build, or validation commands expected for this repo.",
        "known_gaps": "Record current rough edges, missing docs, or follow-up work.",
        "next_steps": "Capture immediate improvements the maintainer should prioritize.",
        "prerequisites": "List required runtimes, package managers, and local tools.",
        "installation": "Describe installation and dependency setup commands.",
        "local_run": "Describe how to run the application or script locally.",
        "checks": "List the commands used to verify the repo.",
        "common_issues": "Document frequent environment and setup problems.",
        "code_review_notes": "Review for bounded scope, tests, and docs impact.",
        "quality_checklist": "- run relevant checks\n- update docs\n- keep change scope focused",
        "main_components": "Describe the major modules, services, scripts, or packages.",
        "data_flow": "Explain how data moves through the project at a high level.",
        "key_risks": "Highlight integration points, brittle assumptions, or setup risks.",
        "documentation_followups": "List additional docs worth adding after this initial pass.",
    }


def render_template(template_name: str, values: dict[str, str]) -> str:
    content = load_template(template_name)
    for key, value in values.items():
        content = content.replace(f"{{{{{key}}}}}", value)
    return content


def _detect_ecosystem(config: RepoConfig, repo_path: Path) -> str:
    configured = config.ecosystem.lower()
    if configured != "auto":
        return configured
    if (repo_path / "package.json").exists():
        return "node"
    if (repo_path / "pyproject.toml").exists() or (repo_path / "requirements.txt").exists() or (repo_path / "setup.py").exists():
        return "python"
    return "generic"


def _iter_discovery_files(repo_path: Path) -> list[Path]:
    files: list[Path] = []
    for path in repo_path.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_PARTS for part in path.parts):
            continue
        if path.name in ENV_EXAMPLE_CANDIDATES or path.suffix.lower() in DISCOVERY_SUFFIXES:
            files.append(path)
    return files


def discover_env_var_names(config: RepoConfig, repo_path: Path) -> list[str]:
    ecosystem = _detect_ecosystem(config, repo_path)
    if ecosystem not in {"python", "node"}:
        return []

    patterns = [
        re.compile(r"os\.getenv\(\s*['\"]([A-Z][A-Z0-9_]*)['\"]"),
        re.compile(r"os\.environ\.get\(\s*['\"]([A-Z][A-Z0-9_]*)['\"]"),
        re.compile(r"os\.environ\[\s*['\"]([A-Z][A-Z0-9_]*)['\"]\s*\]"),
        re.compile(r"process\.env\.([A-Z][A-Z0-9_]*)"),
        re.compile(r"process\.env\[\s*['\"]([A-Z][A-Z0-9_]*)['\"]\s*\]"),
        re.compile(r"(?m)^\s*([A-Z][A-Z0-9_]*)\s*=\s*[^#\n]+$"),
    ]
    names: list[str] = []
    for path in _iter_discovery_files(repo_path):
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern in patterns:
            for match in pattern.findall(text):
                name = match.strip()
                if name and name not in names:
                    names.append(name)
    return names[:30]


def build_env_example_content(var_names: list[str]) -> str:
    lines = [
        "# Example environment variables for local development.",
        "# Replace placeholder values with values from your local environment.",
        "",
    ]
    lines.extend(f"{name}=replace_me" for name in var_names)
    return "\n".join(lines)


def generate_env_example(config: RepoConfig, repo_path: Path, live_mode: bool) -> list[str]:
    if any((repo_path / candidate).exists() for candidate in ENV_EXAMPLE_CANDIDATES):
        return []
    var_names = discover_env_var_names(config, repo_path)
    if not var_names:
        return []
    if live_mode:
        (repo_path / ".env.example").write_text(build_env_example_content(var_names) + "\n", encoding="utf-8")
    return [".env.example"]


def generate_missing_docs(config: RepoConfig, repo_path: Path, docs_expected: list[str], live_mode: bool) -> list[str]:
    values = _guess_overview(config)
    changed: list[str] = []
    for doc_name in docs_expected:
        target = repo_path / doc_name
        if target.exists():
            continue
        template_name = TEMPLATES.get(doc_name)
        if not template_name:
            continue
        content = render_template(template_name, values)
        changed.append(doc_name)
        if live_mode:
            target.write_text(content + "\n", encoding="utf-8")
    changed.extend(generate_env_example(config, repo_path, live_mode))
    return changed


def improve_readme(config: RepoConfig, repo_path: Path, live_mode: bool) -> list[str]:
    assessment = assess_readme_completeness(repo_path)
    if not assessment["exists"] or assessment["missing_sections"]:
        content = render_template("README_TEMPLATE.md", _guess_overview(config))
        if live_mode:
            (repo_path / "README.md").write_text(content + "\n", encoding="utf-8")
        return ["README.md"]
    return []


__all__ = [
    "assess_readme_completeness",
    "build_env_example_content",
    "discover_env_var_names",
    "generate_env_example",
    "generate_missing_docs",
    "improve_readme",
    "render_template",
]
