from __future__ import annotations

import re
from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import RepoConfig, RepoReport
from scripts.generate_docs import assess_readme_completeness, render_template


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def _read_repo_signals(repo_path: Path) -> str:
    snippets: list[str] = []
    for candidate in [repo_path / "README.md", repo_path / "package.json", repo_path / "pyproject.toml"]:
        if candidate.exists():
            snippets.append(candidate.read_text(encoding="utf-8", errors="ignore")[:1500])
    return "\n".join(snippets)


def build_project_suggestions(config: RepoConfig, report: RepoReport, output_dir: Path) -> list[str]:
    signals = _read_repo_signals(config.repo_path)
    readme_status = assess_readme_completeness(config.repo_path)
    suggestions: list[dict[str, str]] = []
    if "api" in signals.lower() or config.ecosystem == "python":
        suggestions.append(
            {
                "title": f"{config.name} Operator Playbook",
                "problem": "The repo likely needs stronger operator-facing documentation and troubleshooting guidance.",
                "target_user": "Maintainers and collaborators who need to operate or extend the project locally.",
                "why_from_repo": f"{config.name} already has maintenance and runtime concerns surfaced during scanning, which suggests value in operational docs.",
                "mvp_scope": "Create a playbook covering setup, common failures, recovery steps, and release-readiness checks.",
                "docs_to_add": "Operator playbook, troubleshooting matrix, and release checklist.",
                "confidence": "0.83",
            }
        )
    if readme_status["missing_sections"]:
        suggestions.append(
            {
                "title": f"{config.name} Documentation Audit Kit",
                "problem": "Documentation gaps slow onboarding and make the repo less portfolio-ready.",
                "target_user": "Future collaborators, reviewers, and the repo owner managing multiple projects.",
                "why_from_repo": "The scan identified README/setup gaps, which points to a repeatable documentation audit workflow as an adjacent asset.",
                "mvp_scope": "Ship a checklist-driven docs audit process plus reusable examples for setup, architecture, and environment docs.",
                "docs_to_add": "Docs checklist, onboarding guide, and architecture notes.",
                "confidence": "0.88",
            }
        )
    if not suggestions:
        suggestions.append(
            {
                "title": f"{config.name} Maintenance Scorecard",
                "problem": "Multi-repo operators need a lightweight way to compare health, docs coverage, and recurring blockers.",
                "target_user": "A solo maintainer with several local repos.",
                "why_from_repo": "This repository fits an existing portfolio maintenance pattern and can inform a shared scorecard approach.",
                "mvp_scope": "Generate health snapshots, docs coverage metrics, and actionable follow-up items.",
                "docs_to_add": "Scorecard definition, metric glossary, and operator usage notes.",
                "confidence": "0.72",
            }
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    files: list[str] = []
    for suggestion in suggestions:
        name = f"{_slugify(config.name)}-{_slugify(suggestion['title'])}.md"
        content = render_template("IDEA_TEMPLATE.md", suggestion)
        target = output_dir / name
        target.write_text(content + "\n", encoding="utf-8")
        files.append(str(target))
    return files


__all__ = ["build_project_suggestions"]
