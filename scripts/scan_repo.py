from __future__ import annotations

import json
from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import Finding, RepoConfig, RepoReport, utc_now_iso
from scripts.run_checks import detect_ecosystem, run_repo_checks


def load_repos(config_path: Path) -> list[RepoConfig]:
    payload = json.loads(config_path.read_text(encoding="utf-8"))
    return [RepoConfig(**item) for item in payload.get("repos", [])]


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


def scan_single_repo(config: RepoConfig) -> RepoReport:
    repo_path = config.repo_path
    accessible = repo_path.exists()
    check_bundle = run_repo_checks(config)
    ecosystem = detect_ecosystem(repo_path, config.ecosystem) if accessible else config.ecosystem
    checks = check_bundle["results"]
    findings = classify_findings(checks, config.docs_expected, repo_path)
    git_branch = next((check.output.strip() for check in checks if check.name == "git branch --show-current" and check.output), "")
    git_status = next((check.output.strip() for check in checks if check.name == "git status --short"), "")
    blockers = [finding.details for finding in findings if finding.priority == "P1"][:5]
    next_actions = [finding.suggested_action for finding in findings if finding.suggested_action][:5]
    return RepoReport(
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


__all__ = ["classify_findings", "load_repos", "scan_single_repo"]
