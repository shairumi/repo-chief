from __future__ import annotations

import json
import os
from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import Finding, RepoConfig, RepoReport, utc_now_iso
from scripts.run_checks import detect_ecosystem, run_repo_checks


def resolve_repos_config_path(base_dir: Path) -> Path:
    env_path = os.getenv("REPO_CHIEF_REPOS_FILE")
    if env_path:
        return Path(env_path)
    local_override = base_dir / "repos.local.json"
    if local_override.exists():
        return local_override
    return base_dir / "repos.json"


def load_repos(config_path: Path) -> list[RepoConfig]:
    payload = json.loads(config_path.read_text(encoding="utf-8"))
    configs = [RepoConfig(**item) for item in payload.get("repos", [])]
    return sorted(configs, key=lambda item: (item.priority, item.name.lower()))


def classify_findings(check_results: list, docs_expected: list[str], repo_path: Path) -> list[Finding]:
    findings: list[Finding] = []
    for check in check_results:
        if check.status != "failed":
            continue
        priority = "P3"
        if any(term in check.name.lower() for term in ("pytest", "ruff", "compileall", "build", "test")):
            priority = "P1"
        elif any(term in check.name.lower() for term in ("todo", "git status")):
            priority = "P2"
        elif any(term in check.name.lower() for term in ("readme", "env", "setup")):
            priority = "P3"
        findings.append(
            Finding(
                priority=priority,
                title=check.name,
                details=check.summary,
                source="check",
                suggested_action=f"Investigate {check.name} and resolve the reported issue.",
            )
        )
    for doc_name in docs_expected:
        if not (repo_path / doc_name).exists():
            findings.append(
                Finding(
                    priority="P3",
                    title=f"Missing {doc_name}",
                    details=f"Expected documentation file is missing: {doc_name}",
                    source="docs_expected",
                    suggested_action=f"Create or restore {doc_name}.",
                    file_path=str(repo_path / doc_name),
                )
            )
    if not findings:
        findings.append(
            Finding(
                priority="P4",
                title="Healthy baseline",
                details="No urgent findings were detected. Focus can shift to documentation polish or adjacent opportunities.",
                source="classification",
            )
        )
    return findings


def derive_top_blockers(findings: list[Finding], check_results: list) -> list[str]:
    blockers: list[str] = []
    for check in check_results:
        if check.status != "failed":
            continue
        blocker = check.summary or check.name
        if blocker and blocker not in blockers:
            blockers.append(blocker)
    for finding in findings:
        if finding.priority != "P1":
            continue
        blocker = finding.details or finding.title
        if blocker and blocker not in blockers:
            blockers.append(blocker)
    return blockers[:5]


def scan_single_repo(config: RepoConfig) -> RepoReport:
    repo_path = config.repo_path
    accessible = repo_path.exists()
    check_bundle = run_repo_checks(config)
    ecosystem = detect_ecosystem(repo_path, config.ecosystem) if accessible else config.ecosystem
    checks = check_bundle["results"]
    findings = classify_findings(checks, config.docs_expected, repo_path)
    git_branch = next((check.output.strip() for check in checks if check.name == "git branch --show-current" and check.output), "")
    git_status = next((check.output.strip() for check in checks if check.name == "git status --short"), "")
    blockers = derive_top_blockers(findings, checks)
    next_actions = [finding.suggested_action for finding in findings if finding.suggested_action][:5]
    return RepoReport(
        mode="dry-run",
        repo_name=config.name,
        repo_path=str(repo_path),
        default_branch=config.default_branch,
        ecosystem=ecosystem,
        timestamp=utc_now_iso(),
        accessible=accessible,
        git_branch=git_branch,
        git_status=git_status,
        findings=findings,
        checks=checks,
        top_blockers=blockers,
        next_actions=next_actions,
        warnings=[] if accessible else [f"Repository path is inaccessible: {repo_path}"],
    )

__all__ = ["classify_findings", "derive_top_blockers", "load_repos", "resolve_repos_config_path", "scan_single_repo"]
