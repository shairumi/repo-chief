from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class RepoConfig:
    name: str
    path: str
    default_branch: str = "main"
    ecosystem: str = "generic"
    checks: list[str] = field(default_factory=list)
    docs_expected: list[str] = field(default_factory=list)
    allow_auto_fix: bool = False
    allow_auto_commit: bool = False
    maintenance_branch: str = "repo-chief-maintenance"
    priority: int = 3
    notes: str = ""

    @property
    def repo_path(self) -> Path:
        return Path(self.path)


@dataclass
class CheckResult:
    name: str
    status: str
    command: list[str] = field(default_factory=list)
    returncode: int | None = None
    summary: str = ""
    output: str = ""


@dataclass
class Finding:
    priority: str
    title: str
    details: str
    source: str
    suggested_action: str = ""
    file_path: str | None = None


@dataclass
class FixAction:
    category: str
    description: str
    files_changed: list[str] = field(default_factory=list)
    commit_prefix: str = "chore"
    commit_message: str = ""
    applied: bool = False
    skipped_reason: str = ""


@dataclass
class CleanupProposal:
    path: str
    git_status: str
    category: str
    risk: str
    recommended_action: str
    safe_to_clean: bool = False
    gitignore_recommended: bool = False


@dataclass
class RepoReport:
    mode: str
    repo_name: str
    repo_path: str
    default_branch: str
    ecosystem: str
    timestamp: str
    accessible: bool
    git_branch: str = ""
    git_status: str = ""
    findings: list[Finding] = field(default_factory=list)
    checks: list[CheckResult] = field(default_factory=list)
    docs_created_or_updated: list[str] = field(default_factory=list)
    project_ideas: list[str] = field(default_factory=list)
    fixes: list[FixAction] = field(default_factory=list)
    commits: list[str] = field(default_factory=list)
    top_blockers: list[str] = field(default_factory=list)
    next_actions: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    cleanup_proposals: list[CleanupProposal] = field(default_factory=list)
    gitignore_updates_recommended: list[str] = field(default_factory=list)


@dataclass
class RunSummary:
    timestamp: str
    mode: str
    repos_scanned: list[str]
    commits_made: list[str]
    checks_passed: int
    checks_failed: int
    docs_created_or_updated: list[str]
    project_suggestions_count: int
    top_blockers: list[str]
    next_recommended_actions: list[str]
    active_priorities: list[str] = field(default_factory=list)
    learned: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)
    telegram_status: str = "not-attempted"
    repo_reports: list[dict[str, Any]] = field(default_factory=list)


def dataclass_to_dict(value: Any) -> Any:
    if hasattr(value, "__dataclass_fields__"):
        return asdict(value)
    return value
