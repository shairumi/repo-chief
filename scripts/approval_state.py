from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import utc_now_iso


APPROVAL_STATE_VERSION = 1


def _default_payload() -> dict[str, Any]:
    return {"version": APPROVAL_STATE_VERSION, "approvals": []}


def ensure_state_file(state_path: Path) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    if not state_path.exists():
        state_path.write_text(json.dumps(_default_payload(), indent=2) + "\n", encoding="utf-8")


def _normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    approvals = payload.get("approvals", [])
    if not isinstance(approvals, list):
        approvals = []
    return {
        "version": payload.get("version", APPROVAL_STATE_VERSION),
        "approvals": approvals,
    }


def _is_expired(record: dict[str, Any], now_iso: str) -> bool:
    expires_at = record.get("expires_at")
    if not expires_at:
        return False
    return expires_at <= now_iso


def load_state(state_path: Path, now_iso: str | None = None) -> dict[str, Any]:
    ensure_state_file(state_path)
    payload = _normalize_payload(json.loads(state_path.read_text(encoding="utf-8")))
    now_iso = now_iso or utc_now_iso()
    changed = False
    for record in payload["approvals"]:
        if record.get("status") == "pending" and _is_expired(record, now_iso):
            record["status"] = "cancelled"
            record["cancelled_at"] = now_iso
            record["cancelled_reason"] = "expired"
            changed = True
    if changed:
        save_state(state_path, payload)
    return payload


def save_state(state_path: Path, payload: dict[str, Any]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(_normalize_payload(payload), indent=2) + "\n", encoding="utf-8")


def list_pending_approvals(
    state_path: Path,
    *,
    repo_name: str | None = None,
    approval_type: str | None = None,
    now_iso: str | None = None,
) -> list[dict[str, Any]]:
    payload = load_state(state_path, now_iso=now_iso)
    pending: list[dict[str, Any]] = []
    for record in payload["approvals"]:
        if record.get("status") != "pending":
            continue
        if repo_name and record.get("repo_name", "").casefold() != repo_name.casefold():
            continue
        if approval_type and record.get("approval_type") != approval_type:
            continue
        pending.append(record)
    return pending


def get_pending_approval(
    state_path: Path,
    repo_name: str,
    approval_type: str,
    *,
    now_iso: str | None = None,
) -> dict[str, Any] | None:
    matches = list_pending_approvals(
        state_path,
        repo_name=repo_name,
        approval_type=approval_type,
        now_iso=now_iso,
    )
    return matches[-1] if matches else None


def create_pending_approval(
    state_path: Path,
    *,
    repo_name: str,
    approval_type: str,
    summary: str,
    expires_at: str | None = None,
    metadata: dict[str, Any] | None = None,
    now_iso: str | None = None,
) -> dict[str, Any]:
    now_iso = now_iso or utc_now_iso()
    payload = load_state(state_path, now_iso=now_iso)
    for record in payload["approvals"]:
        if (
            record.get("status") == "pending"
            and record.get("repo_name", "").casefold() == repo_name.casefold()
            and record.get("approval_type") == approval_type
        ):
            record["status"] = "cancelled"
            record["cancelled_at"] = now_iso
            record["cancelled_reason"] = "superseded"
    record = {
        "repo_name": repo_name,
        "approval_type": approval_type,
        "created_at": now_iso,
        "summary": summary,
        "expires_at": expires_at,
        "status": "pending",
        "metadata": metadata or {},
    }
    payload["approvals"].append(record)
    save_state(state_path, payload)
    return record


def mark_approval_status(
    state_path: Path,
    repo_name: str,
    approval_type: str,
    status: str,
    *,
    now_iso: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    now_iso = now_iso or utc_now_iso()
    payload = load_state(state_path, now_iso=now_iso)
    target: dict[str, Any] | None = None
    for record in payload["approvals"]:
        if (
            record.get("repo_name", "").casefold() == repo_name.casefold()
            and record.get("approval_type") == approval_type
            and record.get("status") in {"pending", "approved"}
        ):
            target = record
    if target is None:
        return None
    target["status"] = status
    if status == "approved":
        target["approved_at"] = now_iso
    elif status == "executed":
        target["executed_at"] = now_iso
    elif status == "cancelled":
        target["cancelled_at"] = now_iso
    if extra:
        target.update(extra)
    save_state(state_path, payload)
    return target


def cancel_pending_approvals(
    state_path: Path,
    *,
    repo_name: str | None = None,
    now_iso: str | None = None,
) -> list[dict[str, Any]]:
    now_iso = now_iso or utc_now_iso()
    payload = load_state(state_path, now_iso=now_iso)
    cancelled: list[dict[str, Any]] = []
    for record in payload["approvals"]:
        if record.get("status") != "pending":
            continue
        if repo_name and record.get("repo_name", "").casefold() != repo_name.casefold():
            continue
        record["status"] = "cancelled"
        record["cancelled_at"] = now_iso
        record["cancelled_reason"] = "operator_cancelled"
        cancelled.append(record)
    if cancelled:
        save_state(state_path, payload)
    return cancelled


__all__ = [
    "cancel_pending_approvals",
    "create_pending_approval",
    "ensure_state_file",
    "get_pending_approval",
    "list_pending_approvals",
    "load_state",
    "mark_approval_status",
    "save_state",
]
