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
README_REQUIRED_SECTIONS = ("overview", "setup", "usage")
README_SECTION_ALIASES = {
    "overview": ("overview", "about", "introduction", "summary"),
    "setup": ("setup", "installation", "install", "getting started", "quickstart"),
    "usage": ("usage", "run", "running", "how to use"),
}
README_TEMPLATE_SECTION_TITLES = {
    "overview": "Overview",
    "setup": "Setup",
    "usage": "Usage",
}


def template_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "templates"


def load_template(template_name: str) -> str:
    return (template_dir() / template_name).read_text(encoding="utf-8")


def assess_readme_completeness(repo_path: Path) -> dict:
    readme = repo_path / "README.md"
    if not readme.exists():
        return {"exists": False, "missing_sections": list(README_REQUIRED_SECTIONS)}
    text = readme.read_text(encoding="utf-8", errors="ignore")
    headings = _extract_readme_headings(text)
    lower_text = text.lower()
    missing = [
        section
        for section in README_REQUIRED_SECTIONS
        if not _has_readme_section(section, headings, lower_text)
    ]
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
    if var_names:
        lines.extend(f"{name}=replace_me" for name in var_names)
    else:
        lines.append("# No environment variables were auto-detected for this repository.")
    return "\n".join(lines)


def generate_env_example(config: RepoConfig, repo_path: Path, live_mode: bool) -> list[str]:
    if any((repo_path / candidate).exists() for candidate in ENV_EXAMPLE_CANDIDATES):
        return []
    var_names = discover_env_var_names(config, repo_path)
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
    readme_path = repo_path / "README.md"
    if not assessment["exists"]:
        content = render_template("README_TEMPLATE.md", _guess_overview(config))
        if live_mode:
            readme_path.write_text(content + "\n", encoding="utf-8")
        return ["README.md"]
    if not assessment["missing_sections"]:
        return []

    original = readme_path.read_text(encoding="utf-8", errors="ignore")
    if _readme_is_nearly_empty(original):
        content = render_template("README_TEMPLATE.md", _guess_overview(config))
    else:
        content = _augment_existing_readme(config, original, assessment["missing_sections"])
    if live_mode:
        readme_path.write_text(content + "\n", encoding="utf-8")
    return ["README.md"]


def _extract_readme_headings(text: str) -> list[str]:
    return [match.group(2).strip().lower() for match in re.finditer(r"^(#{1,6})\s+(.+?)\s*$", text, re.MULTILINE)]


def _has_readme_section(section_name: str, headings: list[str], lower_text: str) -> bool:
    aliases = README_SECTION_ALIASES.get(section_name, (section_name,))
    if any(alias in headings for alias in aliases):
        return True
    return any(alias in lower_text for alias in aliases)


def _readme_is_nearly_empty(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return True
    non_empty_lines = [line for line in stripped.splitlines() if line.strip()]
    word_count = len(re.findall(r"\b\w+\b", stripped))
    return len(non_empty_lines) <= 3 and word_count < 20


def _augment_existing_readme(config: RepoConfig, original: str, missing_sections: list[str]) -> str:
    template_sections = _extract_template_sections(render_template("README_TEMPLATE.md", _guess_overview(config)))
    updated = original.rstrip()
    for section_name in README_REQUIRED_SECTIONS:
        if section_name not in missing_sections:
            continue
        block = template_sections.get(README_TEMPLATE_SECTION_TITLES[section_name], "").strip()
        if not block:
            continue
        updated = _insert_readme_section(updated, section_name, block)
    return updated.rstrip()


def _extract_template_sections(template_text: str) -> dict[str, str]:
    matches = list(re.finditer(r"^##\s+(.+?)\s*$", template_text, re.MULTILINE))
    sections: dict[str, str] = {}
    for index, match in enumerate(matches):
        start = match.start()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(template_text)
        sections[match.group(1).strip()] = template_text[start:end].strip()
    return sections


def _insert_readme_section(text: str, section_name: str, block: str) -> str:
    insert_at = len(text)
    if section_name == "overview":
        match = re.search(r"^##\s+", text, re.MULTILINE)
        insert_at = match.start() if match else len(text)
    elif section_name == "setup":
        insert_at = _find_heading_index(text, README_SECTION_ALIASES["usage"])
    elif section_name == "usage":
        insert_at = _find_heading_after_aliases(text, README_SECTION_ALIASES["setup"])

    before = text[:insert_at].rstrip()
    after = text[insert_at:].lstrip()
    if before:
        before = before + "\n\n"
    if after:
        return f"{before}{block}\n\n{after}".rstrip()
    return f"{before}{block}".rstrip()


def _find_heading_index(text: str, aliases: tuple[str, ...]) -> int:
    for match in re.finditer(r"^##\s+(.+?)\s*$", text, re.MULTILINE):
        heading = match.group(1).strip().lower()
        if heading in aliases:
            return match.start()
    return len(text)


def _find_heading_after_aliases(text: str, aliases: tuple[str, ...]) -> int:
    matches = list(re.finditer(r"^##\s+(.+?)\s*$", text, re.MULTILINE))
    for index, match in enumerate(matches):
        heading = match.group(1).strip().lower()
        if heading not in aliases:
            continue
        if index + 1 < len(matches):
            return matches[index + 1].start()
        return len(text)
    return len(text)


__all__ = [
    "assess_readme_completeness",
    "build_env_example_content",
    "discover_env_var_names",
    "generate_env_example",
    "generate_missing_docs",
    "improve_readme",
    "render_template",
]
