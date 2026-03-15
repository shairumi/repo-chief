from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import RepoReport, utc_now_iso
from scripts.approval_state import (
    cancel_pending_approvals,
    create_pending_approval,
    ensure_state_file,
    get_pending_approval,
    list_pending_approvals,
    mark_approval_status,
)
from scripts.apply_fixes import commit_prefix_for_priority, highest_priority
from scripts.improvement_state import (
    SCORECARD_FIELDS,
    load_golden_repos,
    load_jsonl,
    load_scorecard,
    load_weekly_priorities,
    write_scorecard,
)
from scripts.preflight_cleanup import analyze_dirty_worktree, apply_approved_cleanup
from scripts.run_repo_chief import BASE_DIR, assess_live_readiness, run_repo_chief
from scripts.scan_repo import load_repos, resolve_repos_config_path


OUTPUTS_DIR = BASE_DIR / "outputs"
APPROVALS_PATH = OUTPUTS_DIR / "pending-approvals.json"
DEFAULT_APPROVAL_TTL_HOURS = 24


class OperatorCommandBridge:
    def __init__(
        self,
        *,
        base_dir: Path = BASE_DIR,
        approvals_path: Path = APPROVALS_PATH,
        runner=run_repo_chief,
    ) -> None:
        self.base_dir = base_dir
        self.repos_path = resolve_repos_config_path(base_dir)
        self.outputs_dir = base_dir / "outputs"
        self.summary_json_path = self.outputs_dir / "latest-summary.json"
        self.summary_md_path = self.outputs_dir / "latest-summary.md"
        self.reports_dir = self.outputs_dir / "repo-reports"
        self.ideas_dir = self.outputs_dir / "project-ideas"
        self.feedback_log_path = self.outputs_dir / "operator-feedback.jsonl"
        self.postmortems_path = self.outputs_dir / "postmortems.jsonl"
        self.scorecard_json_path = self.outputs_dir / "scorecard.json"
        self.scorecard_md_path = self.outputs_dir / "scorecard.md"
        self.weekly_priorities_path = base_dir / "config" / "weekly_priorities.json"
        self.golden_repos_path = base_dir / "config" / "golden_repos.json"
        self.approvals_path = approvals_path
        self.runner = runner
        ensure_state_file(self.approvals_path)

    def parse_command(self, message: str) -> dict[str, Any] | None:
        text = (message or "").strip()
        if not text.startswith("/"):
            return None
        parts = text.split()
        command = parts[0].casefold()
        repo = " ".join(parts[1:]).strip() or None
        known = {
            "/help",
            "/status",
            "/repos",
            "/dryrun",
            "/live",
            "/report",
            "/summary",
            "/ideas",
            "/idea",
            "/feedback",
            "/priorities",
            "/scorecard",
            "/golden",
            "/postmortem",
            "/preflight",
            "/approve_cleanup",
            "/approve_live",
            "/cancel",
        }
        if command not in known:
            return None
        return {"command": command, "repo": repo}

    def handle_message(self, message: str) -> dict[str, Any]:
        parsed = self.parse_command(message)
        if parsed is None:
            return {"handled": False, "response": ""}

        command = parsed["command"]
        repo_name = parsed["repo"]

        if command == "/help":
            return {"handled": True, "response": self.format_help()}
        if command == "/status":
            return {"handled": True, "response": self.handle_status()}
        if command == "/repos":
            return {"handled": True, "response": self.handle_repos()}
        if command == "/dryrun":
            return {"handled": True, "response": self.handle_dryrun(repo_name)}
        if command == "/live":
            return {"handled": True, "response": self.handle_live(repo_name)}
        if command == "/report":
            return {"handled": True, "response": self.handle_report(repo_name)}
        if command == "/summary":
            return {"handled": True, "response": self.handle_summary()}
        if command == "/ideas":
            return {"handled": True, "response": self.handle_ideas()}
        if command == "/idea":
            return {"handled": True, "response": self.handle_idea(repo_name)}
        if command == "/feedback":
            return {"handled": True, "response": self.handle_feedback(repo_name)}
        if command == "/priorities":
            return {"handled": True, "response": self.handle_priorities()}
        if command == "/scorecard":
            return {"handled": True, "response": self.handle_scorecard()}
        if command == "/golden":
            return {"handled": True, "response": self.handle_golden()}
        if command == "/postmortem":
            return {"handled": True, "response": self.handle_postmortem()}
        if command == "/preflight":
            return {"handled": True, "response": self.handle_preflight(repo_name)}
        if command == "/approve_cleanup":
            return {"handled": True, "response": self.handle_approve_cleanup(repo_name)}
        if command == "/approve_live":
            return {"handled": True, "response": self.handle_approve_live(repo_name)}
        if command == "/cancel":
            return {"handled": True, "response": self.handle_cancel()}
        return {"handled": False, "response": ""}

    def format_help(self) -> str:
        return (
            "Repo-Chief Control Panel\n\n"
            "Commands:\n"
            "/help - Show this control panel.\n"
            "/status - Show repo count, last run mode, summary path, and pending approvals.\n"
            "/repos - List configured repos and repo policy flags.\n"
            "/dryrun - Run dry-run across configured repos.\n"
            "/dryrun PlayRank - Run dry-run for one repo.\n"
            "/summary - Show the latest aggregate summary.\n"
            "/report PlayRank - Show the latest repo report summary.\n"
            "/ideas - List latest idea files.\n"
            "/idea PlayRank - Show the latest idea for one repo.\n"
            "/feedback PlayRank - Show the feedback log template for one repo.\n"
            "/priorities - Show active weekly priorities.\n"
            "/scorecard - Show the improvement scorecard.\n"
            "/golden - Run dry-run checks across the golden repo set.\n"
            "/postmortem - Show recent misses and added rules.\n"
            "/preflight AuraLCI - Inspect dirty worktree cleanup readiness.\n"
            "/live PlayRank - Create a gated live proposal.\n"
            "/approve_live PlayRank - Execute a pending live proposal.\n"
            "/approve_cleanup AuraLCI - Execute an approved safe cleanup proposal.\n"
            "/cancel - Cancel all pending approvals.\n\n"
            "Telegram buttons are not implemented in repo-chief. The operator console is text-first by design."
        )

    def _load_configs(self) -> list:
        return load_repos(self.repos_path)

    def _find_repo_config(self, repo_name: str | None):
        if not repo_name:
            return None
        requested = repo_name.casefold()
        for config in self._load_configs():
            if config.name.casefold() == requested:
                return config
        return None

    def _require_repo(self, repo_name: str | None):
        if not repo_name:
            return None, "A repo name is required. Example: /dryrun PlayRank"
        config = self._find_repo_config(repo_name)
        if config is None:
            return None, f"Unknown repo: {repo_name}. Use /repos to list configured repositories."
        return config, ""

    def _load_latest_summary_payload(self) -> dict[str, Any] | None:
        if not self.summary_json_path.exists():
            return None
        return json.loads(self.summary_json_path.read_text(encoding="utf-8"))

    def _expiry_from_now(self, hours: int = DEFAULT_APPROVAL_TTL_HOURS) -> str:
        from datetime import datetime, timedelta, timezone

        return (
            datetime.now(timezone.utc).replace(microsecond=0) + timedelta(hours=hours)
        ).isoformat()

    def handle_status(self) -> str:
        configs = self._load_configs()
        latest = self._load_latest_summary_payload()
        pending = list_pending_approvals(self.approvals_path)
        priorities = load_weekly_priorities(self.weekly_priorities_path).get("active_priorities", [])
        last_mode = latest.get("mode", "unknown") if latest else "not-run"
        summary_path = str(self.summary_md_path) if self.summary_md_path.exists() else "not-written"
        return (
            "Repo-Chief Status\n\n"
            f"Configured repos: {len(configs)}\n"
            f"Last run mode: {last_mode}\n"
            f"Last summary path: {summary_path}\n"
            f"Pending approvals: {len(pending)}\n"
            f"Active priorities: {', '.join(priorities) or 'none'}\n\n"
            f"{self._pending_lines(pending)}"
        )

    def _pending_lines(self, pending: list[dict[str, Any]]) -> str:
        if not pending:
            return "No pending approvals."
        lines = ["Pending approvals:"]
        for record in pending:
            lines.append(
                f"- {record['repo_name']} | {record['approval_type']} | created {record.get('created_at', 'unknown')}"
            )
        return "\n".join(lines)

    def handle_repos(self) -> str:
        lines = ["Configured Repos"]
        for config in self._load_configs():
            lines.append(
                f"- {config.name} | ecosystem={config.ecosystem} | "
                f"allow_auto_fix={'yes' if config.allow_auto_fix else 'no'} | "
                f"allow_auto_commit={'yes' if config.allow_auto_commit else 'no'}"
            )
        return "\n".join(lines)

    def handle_dryrun(self, repo_name: str | None) -> str:
        try:
            summary, reports, paths = self.runner(
                mode="dry-run",
                repo_name=repo_name,
                run_all=repo_name is None,
                max_repos=None,
                approve_cleanup=False,
                send_telegram_summary=False,
            )
        except ValueError as exc:
            return str(exc)
        return self.format_run_result(summary, reports, paths)

    def _expected_files(self, report: RepoReport) -> list[str]:
        files: list[str] = []
        for fix in report.fixes:
            for path in fix.files_changed:
                name = Path(path).name
                if name and name not in files:
                    files.append(name)
        return files[:6]

    def _safe_scope_label(self, report: RepoReport) -> str:
        categories = {fix.category for fix in report.fixes if fix.files_changed}
        if not categories:
            return "no bounded edits proposed"
        if categories <= {"docs"}:
            return "docs/config only"
        if categories <= {"docs", "cleanup"}:
            return "docs plus low-risk cleanup"
        return "mixed bounded maintenance"

    def _cleanup_counts(self, report: RepoReport) -> tuple[int, int]:
        safe_count = sum(1 for proposal in report.cleanup_proposals if proposal.safe_to_clean)
        manual_count = sum(1 for proposal in report.cleanup_proposals if not proposal.safe_to_clean)
        return safe_count, manual_count

    def _live_proposal_summary(self, config, report: RepoReport) -> str:
        expected_files = self._expected_files(report)
        prefix = commit_prefix_for_priority(highest_priority(report.findings))
        clean_worktree = "yes" if not report.cleanup_proposals else "no"
        lines = [
            f"Live Run Proposal: {config.name}",
            "",
            "Readiness:",
            f"- clean working tree: {clean_worktree}",
            f"- safe scope: {self._safe_scope_label(report)}",
        ]
        if expected_files:
            lines.append("- expected files: " + ", ".join(expected_files))
        else:
            lines.append("- expected files: none")
        lines.append(f"- expected commit prefix: {prefix}")
        if report.cleanup_proposals:
            safe_count, manual_count = self._cleanup_counts(report)
            lines.append(
                f"- cleanup needed first: yes (safe={safe_count}, manual-review={manual_count})"
            )
        else:
            lines.append("- cleanup needed first: no")
        lines.append("")
        lines.append(f"Approve with:\n/approve_live {config.name}")
        return "\n".join(lines)

    def handle_live(self, repo_name: str | None) -> str:
        config, error = self._require_repo(repo_name)
        if config is None:
            return error
        report, ready = assess_live_readiness(config)
        safe_count, manual_count = self._cleanup_counts(report)
        if report.cleanup_proposals:
            cleanup_summary = self._cleanup_summary(config.name, report)
            if safe_count > 0:
                create_pending_approval(
                    self.approvals_path,
                    repo_name=config.name,
                    approval_type="cleanup",
                    summary=cleanup_summary,
                    expires_at=self._expiry_from_now(),
                    metadata={"safe_cleanup_candidates": safe_count, "manual_review_items": manual_count},
                )
            self._increment_blocked_live_runs()
            if manual_count > 0 or not ready:
                return cleanup_summary
        summary = self._live_proposal_summary(config, report)
        create_pending_approval(
            self.approvals_path,
            repo_name=config.name,
            approval_type="live",
            summary=summary,
            expires_at=self._expiry_from_now(),
            metadata={
                "expected_files": self._expected_files(report),
                "expected_commit_prefix": commit_prefix_for_priority(highest_priority(report.findings)),
                "safe_scope": self._safe_scope_label(report),
            },
        )
        return summary

    def _repo_report_payload(self, repo_name: str) -> dict[str, Any] | None:
        payload = self._load_latest_summary_payload()
        if not payload:
            return None
        for report in payload.get("repo_reports", []):
            if report.get("repo_name", "").casefold() == repo_name.casefold():
                return report
        return None

    def handle_report(self, repo_name: str | None) -> str:
        config, error = self._require_repo(repo_name)
        if config is None:
            return error
        report = self._repo_report_payload(config.name)
        path = self.reports_dir / f"{config.name}.md"
        if report is None or not path.exists():
            return f"No report found for {config.name}. Run /dryrun {config.name} first."
        fixes = report.get("fixes", [])
        proposed_docs = report.get("proposed_docs_updates", report.get("docs_created_or_updated", []))
        blockers = report.get("top_blockers", [])
        return (
            f"Repo Report: {config.name}\n\n"
            f"Path: {path}\n"
            f"Checks: {len(report.get('checks', []))}\n"
            f"Fixes: {len(fixes)}\n"
            f"Docs: {len(proposed_docs)}\n"
            f"Top blocker: {blockers[0] if blockers else 'none'}"
        )

    def handle_summary(self) -> str:
        payload = self._load_latest_summary_payload()
        if not payload or not self.summary_md_path.exists():
            return "No aggregate summary found yet. Run /dryrun first."
        learned = payload.get("learned", [])
        changed = payload.get("changed", [])
        calibration = ""
        if learned or changed:
            calibration = (
                "\nI learned:\n"
                + ("\n".join(f"- {item}" for item in learned) if learned else "- none")
                + "\nI changed:\n"
                + ("\n".join(f"- {item}" for item in changed) if changed else "- none")
            )
        return (
            "Repo-Chief Summary\n\n"
            f"Mode: {payload.get('mode', 'unknown')}\n"
            f"Repos scanned: {len(payload.get('repos_scanned', []))}\n"
            f"Checks passed: {payload.get('checks_passed', 0)}\n"
            f"Checks failed: {payload.get('checks_failed', 0)}\n"
            f"Project suggestions: {payload.get('project_suggestions_count', 0)}\n"
            f"Active priorities: {', '.join(payload.get('active_priorities', [])) or 'none'}\n"
            f"Path: {self.summary_md_path}"
            f"{calibration}"
        )

    def _latest_idea_files(self, repo_name: str | None = None) -> list[Path]:
        if not self.ideas_dir.exists():
            return []
        files = sorted(self.ideas_dir.glob("*.md"), key=lambda item: item.stat().st_mtime, reverse=True)
        if repo_name:
            prefix = repo_name.casefold()
            files = [item for item in files if item.stem.casefold().startswith(prefix)]
        return files

    def _idea_excerpt(self, path: Path) -> str:
        lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        for line in lines:
            if not line.startswith("#"):
                return line[:120]
        return "No summary available."

    def handle_ideas(self) -> str:
        files = self._latest_idea_files()[:5]
        if not files:
            return "No project idea files found yet."
        lines = ["Latest Project Ideas"]
        for path in files:
            lines.append(f"- {path.name} | {self._idea_excerpt(path)}")
        return "\n".join(lines)

    def handle_idea(self, repo_name: str | None) -> str:
        config, error = self._require_repo(repo_name)
        if config is None:
            return error
        files = self._latest_idea_files(config.name)
        if not files:
            return f"No project idea file found for {config.name}."
        path = files[0]
        return f"Idea: {config.name}\n\nPath: {path}\nSummary: {self._idea_excerpt(path)}"

    def handle_feedback(self, repo_name: str | None) -> str:
        repo_label = repo_name or "<repo>"
        template = {
            "timestamp": utc_now_iso(),
            "repo": repo_label,
            "run_mode": "dry-run",
            "what_was_useful": "",
            "what_was_noisy": "",
            "what_was_missed": "",
            "rating": 4,
        }
        return (
            "Repo-Chief Feedback\n\n"
            f"Write feedback entries to: {self.feedback_log_path}\n"
            "Use one JSON object per line.\n\n"
            f"Template:\n{json.dumps(template, indent=2)}"
        )

    def handle_priorities(self) -> str:
        payload = load_weekly_priorities(self.weekly_priorities_path)
        priorities = payload.get("active_priorities", [])
        lines = ["Weekly Priorities"]
        lines.extend(f"- {item}" for item in priorities or ["none"])
        if payload.get("notes"):
            lines.append("")
            lines.append(f"Notes: {payload['notes']}")
        lines.append(f"Path: {self.weekly_priorities_path}")
        return "\n".join(lines)

    def handle_scorecard(self) -> str:
        payload = load_scorecard(self.scorecard_json_path)
        lines = ["Repo-Chief Scorecard"]
        for field in SCORECARD_FIELDS:
            lines.append(f"- {field.replace('_', ' ')}: {payload.get(field, 0)}")
        lines.append(f"Path: {self.scorecard_json_path}")
        return "\n".join(lines)

    def handle_golden(self) -> str:
        golden_repos = load_golden_repos(self.golden_repos_path)
        if not golden_repos:
            return f"No golden repos configured. Edit {self.golden_repos_path} first."
        lines = ["Golden Repo Regression Run"]
        for repo_name in golden_repos:
            try:
                _summary, reports, _paths = self.runner(
                    mode="dry-run",
                    repo_name=repo_name,
                    run_all=False,
                    max_repos=None,
                    approve_cleanup=False,
                    send_telegram_summary=False,
                )
            except ValueError as exc:
                lines.append(f"- {repo_name}: {exc}")
                continue
            report = reports[0]
            lines.append(
                f"- {repo_name}: checks_failed={sum(1 for check in report.checks if check.status == 'failed')} | "
                f"top_blocker={(report.top_blockers[0] if report.top_blockers else 'none')}"
            )
        lines.append(f"Config: {self.golden_repos_path}")
        return "\n".join(lines)

    def handle_postmortem(self) -> str:
        entries = load_jsonl(self.postmortems_path)
        if not entries:
            return f"No postmortems logged yet. Path: {self.postmortems_path}"
        lines = ["Recent Postmortems"]
        for entry in entries[-3:]:
            lines.append(
                f"- miss={entry.get('miss', 'n/a')} | rule={entry.get('rule_added', 'n/a')} | status={entry.get('status', 'n/a')}"
            )
        lines.append(f"Path: {self.postmortems_path}")
        return "\n".join(lines)

    def _cleanup_summary(self, repo_name: str, report: RepoReport) -> str:
        safe_count, manual_count = self._cleanup_counts(report)
        lines = [
            f"Cleanup Proposal: {repo_name}",
            "",
            f"Dirty items detected: {len(report.cleanup_proposals)}",
            f"Safe cleanup candidates: {safe_count}",
            f"Manual-review items: {manual_count}",
            "",
        ]
        if safe_count > 0:
            lines.append(f"Approve with:\n/approve_cleanup {repo_name}")
        else:
            lines.append("Repo-Chief cannot safely auto-clean this state.")
        if manual_count > 0:
            lines.append("Manual review required before live mode.")
        return "\n".join(lines)

    def handle_preflight(self, repo_name: str | None) -> str:
        config, error = self._require_repo(repo_name)
        if config is None:
            return error
        report, _ready = assess_live_readiness(config)
        safe_count, _manual_count = self._cleanup_counts(report)
        summary = self._cleanup_summary(config.name, report) if report.cleanup_proposals else (
            f"Preflight Status: {config.name}\n\nDirty items detected: 0\nSafe cleanup candidates: 0\nManual-review items: 0\n\nRepo is ready for live review."
        )
        if safe_count > 0:
            create_pending_approval(
                self.approvals_path,
                repo_name=config.name,
                approval_type="cleanup",
                summary=summary,
                expires_at=self._expiry_from_now(),
                metadata={"safe_cleanup_candidates": safe_count},
            )
        return summary

    def handle_approve_cleanup(self, repo_name: str | None) -> str:
        config, error = self._require_repo(repo_name)
        if config is None:
            return error
        approval = get_pending_approval(self.approvals_path, config.name, "cleanup")
        if approval is None:
            return f"No pending cleanup approval found for {config.name}. Run /preflight {config.name} first."
        proposals, gitignore_patterns = analyze_dirty_worktree(config.repo_path)
        safe_count = sum(1 for proposal in proposals if proposal.safe_to_clean)
        if safe_count == 0:
            mark_approval_status(
                self.approvals_path,
                config.name,
                "cleanup",
                "cancelled",
                extra={"cancelled_reason": "no_safe_cleanup_candidates"},
            )
            return f"Cleanup approval for {config.name} is stale. No safe cleanup candidates remain."
        mark_approval_status(self.approvals_path, config.name, "cleanup", "approved")
        changed = apply_approved_cleanup(config.repo_path, proposals, gitignore_patterns)
        refreshed, _patterns = analyze_dirty_worktree(config.repo_path)
        remaining_safe = sum(1 for proposal in refreshed if proposal.safe_to_clean)
        remaining_manual = sum(1 for proposal in refreshed if not proposal.safe_to_clean)
        mark_approval_status(
            self.approvals_path,
            config.name,
            "cleanup",
            "executed",
            extra={
                "changed_paths": changed,
                "remaining_dirty_items": len(refreshed),
            },
        )
        lines = [
            f"Cleanup Executed: {config.name}",
            "",
            f"Removed paths: {len(changed)}",
            f"Remaining dirty items: {len(refreshed)}",
            f"Remaining safe cleanup candidates: {remaining_safe}",
            f"Remaining manual-review items: {remaining_manual}",
        ]
        if remaining_manual > 0:
            lines.append("")
            lines.append("Manual review is still required before live mode.")
        elif len(refreshed) == 0:
            lines.append("")
            lines.append(f"Cleanup complete. Re-run /live {config.name} to prepare a live proposal.")
        return "\n".join(lines)

    def handle_approve_live(self, repo_name: str | None) -> str:
        config, error = self._require_repo(repo_name)
        if config is None:
            return error
        approval = get_pending_approval(self.approvals_path, config.name, "live")
        if approval is None:
            return f"No pending live approval found for {config.name}. Run /live {config.name} first."
        report, ready = assess_live_readiness(config)
        if not ready or report.cleanup_proposals:
            mark_approval_status(
                self.approvals_path,
                config.name,
                "live",
                "cancelled",
                extra={"cancelled_reason": "readiness_changed"},
            )
            return (
                f"Live approval for {config.name} is no longer ready.\n\n"
                f"{self._cleanup_summary(config.name, report)}"
            )
        mark_approval_status(self.approvals_path, config.name, "live", "approved")
        summary, reports, paths = self.runner(
            mode="live",
            repo_name=config.name,
            run_all=False,
            max_repos=None,
            approve_cleanup=False,
            send_telegram_summary=False,
        )
        mark_approval_status(
            self.approvals_path,
            config.name,
            "live",
            "executed",
            extra={"result_mode": "live", "summary_path": paths["summary_markdown"]},
        )
        return self.format_run_result(summary, reports, paths)

    def handle_cancel(self) -> str:
        cancelled = cancel_pending_approvals(self.approvals_path)
        if not cancelled:
            return "No pending approvals to cancel."
        return f"Cancelled {len(cancelled)} pending approval(s)."

    def _increment_blocked_live_runs(self) -> None:
        payload = load_scorecard(self.scorecard_json_path)
        payload["blocked_live_runs_count"] = payload.get("blocked_live_runs_count", 0) + 1
        write_scorecard(self.scorecard_json_path, payload, self.scorecard_md_path)

    def format_run_result(self, summary, reports: list[RepoReport], paths: dict[str, str]) -> str:
        calibration_lines: list[str] = []
        if getattr(summary, "learned", None):
            calibration_lines.extend(["", "I learned"])
            calibration_lines.extend(f"- {item}" for item in summary.learned)
        if getattr(summary, "changed", None):
            calibration_lines.extend(["", "I changed"])
            calibration_lines.extend(f"- {item}" for item in summary.changed)
        if len(reports) == 1:
            report = reports[0]
            fixes = [fix for fix in report.fixes if fix.files_changed]
            docs_count = len(report.docs_created_or_updated)
            lines = [
                f"Repo-Chief {'Live Run' if summary.mode == 'live' else 'Dry-Run'} Complete",
                "",
                f"Repo: {report.repo_name}",
                f"Mode: {summary.mode}",
                f"Checks passed: {sum(1 for check in report.checks if check.status == 'passed')}",
                f"Checks failed: {sum(1 for check in report.checks if check.status == 'failed')}",
                f"{'Applied fixes' if summary.mode == 'live' else 'Proposed fixes'}: {len(fixes) if fixes else 'none'}",
                f"{'Docs updated' if summary.mode == 'live' else 'Proposed docs updates'}: {docs_count if docs_count else 'none'}",
                f"Project ideas: {len(report.project_ideas)}",
                "",
                "Files:",
                f"- {self.reports_dir / (report.repo_name + '.md')}",
                f"- {paths['summary_markdown']}",
            ]
            lines.extend(calibration_lines)
            return "\n".join(lines)
        lines = [
            f"Repo-Chief {'Live Run' if summary.mode == 'live' else 'Dry-Run'} Complete",
            "",
            f"Repos scanned: {len(summary.repos_scanned)}",
            f"Mode: {summary.mode}",
            f"Checks passed: {summary.checks_passed}",
            f"Checks failed: {summary.checks_failed}",
            f"Project ideas: {summary.project_suggestions_count}",
            f"Active priorities: {', '.join(getattr(summary, 'active_priorities', [])) or 'none'}",
            "",
            "Files:",
            f"- {paths['summary_markdown']}",
        ]
        lines.extend(calibration_lines)
        return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Repo-Chief deterministic Telegram operator command bridge")
    parser.add_argument("--message", required=True, help="Telegram or operator message text to interpret.")
    args = parser.parse_args()
    bridge = OperatorCommandBridge()
    result = bridge.handle_message(args.message)
    if not result["handled"]:
        print("NOT_HANDLED")
        return 1
    print(result["response"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
