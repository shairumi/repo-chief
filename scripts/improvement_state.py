from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import RepoReport, RunSummary, utc_now_iso


DEFAULT_WEEKLY_PRIORITIES = {
    "active_priorities": ["reliability", "noise reduction", "safer live runs"],
    "notes": "Keep operator trust high. Prefer signal over volume.",
    "updated_at": None,
}

DEFAULT_GOLDEN_REPOS = {
    "golden_repos": ["PlayRank", "AuraLCI"],
}

SCORECARD_FIELDS = [
    "total_runs",
    "dry_runs",
    "live_runs",
    "runs_with_zero_manual_follow_up",
    "real_issues_caught",
    "safe_fixes_committed",
    "rollbacks_required",
    "noisy_findings_count",
    "blocked_live_runs_count",
]


def _ensure_json_file(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _ensure_jsonl_file(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text("", encoding="utf-8")


def ensure_feedback_log(path: Path) -> None:
    _ensure_jsonl_file(path)


def ensure_postmortem_log(path: Path) -> None:
    _ensure_jsonl_file(path)


def ensure_weekly_priorities(path: Path) -> None:
    _ensure_json_file(path, DEFAULT_WEEKLY_PRIORITIES)


def ensure_golden_repos(path: Path) -> None:
    _ensure_json_file(path, DEFAULT_GOLDEN_REPOS)


def _default_scorecard() -> dict[str, Any]:
    payload = {field: 0 for field in SCORECARD_FIELDS}
    payload["meta"] = {
        "last_feedback_timestamp": "",
        "last_postmortem_timestamp": "",
        "last_priorities_signature": "",
    }
    return payload


def ensure_scorecard(path: Path) -> None:
    _ensure_json_file(path, _default_scorecard())


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    _ensure_jsonl_file(path)
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    _ensure_jsonl_file(path)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload) + "\n")


def append_feedback_entry(
    path: Path,
    *,
    repo: str,
    run_mode: str,
    what_was_useful: str,
    what_was_noisy: str,
    what_was_missed: str,
    rating: int | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    entry = {
        "timestamp": timestamp or utc_now_iso(),
        "repo": repo,
        "run_mode": run_mode,
        "what_was_useful": what_was_useful,
        "what_was_noisy": what_was_noisy,
        "what_was_missed": what_was_missed,
    }
    if rating is not None:
        entry["rating"] = rating
    append_jsonl(path, entry)
    return entry


def append_postmortem_entry(
    path: Path,
    *,
    miss: str,
    cause: str,
    rule_added: str,
    follow_up_action: str,
    status: str,
    timestamp: str | None = None,
) -> dict[str, Any]:
    entry = {
        "timestamp": timestamp or utc_now_iso(),
        "miss": miss,
        "cause": cause,
        "rule_added": rule_added,
        "follow_up_action": follow_up_action,
        "status": status,
    }
    append_jsonl(path, entry)
    return entry


def load_weekly_priorities(path: Path) -> dict[str, Any]:
    ensure_weekly_priorities(path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {
        "active_priorities": payload.get("active_priorities", []),
        "notes": payload.get("notes", ""),
        "updated_at": payload.get("updated_at"),
    }


def load_golden_repos(path: Path) -> list[str]:
    ensure_golden_repos(path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [str(item) for item in payload.get("golden_repos", [])]


def load_scorecard(path: Path) -> dict[str, Any]:
    ensure_scorecard(path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    for field in SCORECARD_FIELDS:
        payload.setdefault(field, 0)
    payload.setdefault(
        "meta",
        {
            "last_feedback_timestamp": "",
            "last_postmortem_timestamp": "",
            "last_priorities_signature": "",
        },
    )
    return payload


def write_scorecard(path: Path, payload: dict[str, Any], markdown_path: Path | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    if markdown_path is not None:
        markdown_path.write_text(render_scorecard_markdown(payload), encoding="utf-8")


def _priorities_signature(priorities: dict[str, Any]) -> str:
    return json.dumps(priorities.get("active_priorities", []), sort_keys=True)


def _latest_timestamp(entries: list[dict[str, Any]]) -> str:
    if not entries:
        return ""
    return max(str(entry.get("timestamp", "")) for entry in entries)


def derive_learning_and_changes(
    *,
    scorecard: dict[str, Any],
    feedback_entries: list[dict[str, Any]],
    postmortems: list[dict[str, Any]],
    priorities: dict[str, Any],
) -> tuple[list[str], list[str]]:
    learned: list[str] = []
    changed: list[str] = []
    last_feedback = scorecard.get("meta", {}).get("last_feedback_timestamp", "")
    last_postmortem = scorecard.get("meta", {}).get("last_postmortem_timestamp", "")
    last_priorities_signature = scorecard.get("meta", {}).get("last_priorities_signature", "")

    new_feedback = [entry for entry in feedback_entries if str(entry.get("timestamp", "")) > last_feedback]
    new_postmortems = [entry for entry in postmortems if str(entry.get("timestamp", "")) > last_postmortem]
    priorities_signature = _priorities_signature(priorities)

    for entry in new_feedback[-2:]:
        repo = entry.get("repo", "unknown repo")
        if entry.get("what_was_missed"):
            learned.append(f"{repo}: missed {entry['what_was_missed']}")
        elif entry.get("what_was_noisy"):
            learned.append(f"{repo}: reduce noise around {entry['what_was_noisy']}")
        elif entry.get("what_was_useful"):
            learned.append(f"{repo}: keep surfacing {entry['what_was_useful']}")

    if priorities_signature != last_priorities_signature and priorities.get("active_priorities"):
        changed.append("Weekly priorities updated: " + ", ".join(priorities["active_priorities"][:3]))

    for entry in new_postmortems[-2:]:
        if entry.get("rule_added"):
            changed.append(f"Rule added: {entry['rule_added']}")
        elif entry.get("follow_up_action"):
            changed.append(f"Follow-up: {entry['follow_up_action']}")

    return learned[:2], changed[:2]


def _zero_manual_follow_up(reports: list[RepoReport]) -> bool:
    for report in reports:
        if report.next_actions or report.cleanup_proposals:
            return False
        if any(check.status == "failed" for check in report.checks):
            return False
    return True


def update_scorecard(
    scorecard_path: Path,
    scorecard_md_path: Path,
    *,
    summary: RunSummary,
    reports: list[RepoReport],
    feedback_entries: list[dict[str, Any]],
    postmortems: list[dict[str, Any]],
    priorities: dict[str, Any],
    blocked_live_run: bool = False,
) -> dict[str, Any]:
    payload = load_scorecard(scorecard_path)
    payload["total_runs"] += 1
    if summary.mode == "live":
        payload["live_runs"] += 1
    else:
        payload["dry_runs"] += 1
    if _zero_manual_follow_up(reports):
        payload["runs_with_zero_manual_follow_up"] += 1
    payload["real_issues_caught"] += sum(
        1
        for report in reports
        for finding in report.findings
        if finding.priority in {"P1", "P2", "P3"} and finding.title != "Healthy baseline"
    )
    payload["safe_fixes_committed"] += len(summary.commits_made)
    payload["noisy_findings_count"] = sum(1 for entry in feedback_entries if entry.get("what_was_noisy"))
    payload["rollbacks_required"] = sum(
        1
        for entry in postmortems
        if "rollback" in str(entry.get("status", "")).casefold()
        or "rollback" in str(entry.get("follow_up_action", "")).casefold()
    )
    if blocked_live_run:
        payload["blocked_live_runs_count"] += 1

    payload["meta"]["last_feedback_timestamp"] = _latest_timestamp(feedback_entries)
    payload["meta"]["last_postmortem_timestamp"] = _latest_timestamp(postmortems)
    payload["meta"]["last_priorities_signature"] = _priorities_signature(priorities)

    write_scorecard(scorecard_path, payload, scorecard_md_path)
    return payload


def render_scorecard_markdown(payload: dict[str, Any]) -> str:
    lines = ["# Repo-Chief Scorecard", ""]
    for field in SCORECARD_FIELDS:
        label = field.replace("_", " ").capitalize()
        lines.append(f"- {label}: {payload.get(field, 0)}")
    return "\n".join(lines) + "\n"


__all__ = [
    "SCORECARD_FIELDS",
    "append_feedback_entry",
    "append_postmortem_entry",
    "derive_learning_and_changes",
    "ensure_feedback_log",
    "ensure_golden_repos",
    "ensure_postmortem_log",
    "ensure_scorecard",
    "ensure_weekly_priorities",
    "load_golden_repos",
    "load_jsonl",
    "load_scorecard",
    "load_weekly_priorities",
    "render_scorecard_markdown",
    "update_scorecard",
    "write_scorecard",
]
