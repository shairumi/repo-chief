from __future__ import annotations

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
    return changed


def improve_readme(config: RepoConfig, repo_path: Path, live_mode: bool) -> list[str]:
    assessment = assess_readme_completeness(repo_path)
    if not assessment["exists"] or assessment["missing_sections"]:
        content = render_template("README_TEMPLATE.md", _guess_overview(config))
        if live_mode:
            (repo_path / "README.md").write_text(content + "\n", encoding="utf-8")
        return ["README.md"]
    return []


__all__ = ["assess_readme_completeness", "generate_missing_docs", "improve_readme", "render_template"]
