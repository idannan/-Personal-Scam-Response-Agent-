"""Human-in-the-loop decision helpers (TASK-208).

SRS:221-227 / FR-07 and FSD:131-147 require three decisions — APPROVED,
REJECTED and MODIFIED — with an audit trail. BR-04 (FSD:271-273) forbids any
risky action without approval.

The helpers are pure: they only produce state patches. ``approval_record`` is
the single seam where a future persistence task (TASK-302/Laravel) can write
to the ``approvals`` table without changing the graph.
"""

from __future__ import annotations

import json
from typing import Any

from models.state import APPROVAL_REQUIRED_ACTIONS, AgentSharedState, ApprovalStatus

DECISIONS = frozenset({"APPROVED", "REJECTED", "MODIFIED"})

_DECISION_PREFIX = "hitl_decision:"
_REJECT_PREFIX = "hitl_rejected:"


def approval_id(report_id: str) -> str:
    """Deterministic id used by the ``hitl_approval_required`` SSE event."""
    return f"app-{report_id}"


def _action_field(action: Any, field: str, default: Any = None) -> Any:
    if isinstance(action, dict):
        return action.get(field, default)
    return getattr(action, field, default)


def approval_record(
    state: AgentSharedState, decision: str, user_feedback: str | None = None
) -> dict[str, Any]:
    """Payload a persistence layer can store in ``approvals`` (no DB call)."""
    first = state.proposed_actions[0] if state.proposed_actions else None
    return {
        "id": approval_id(state.report_id),
        "report_id": state.report_id,
        "proposed_action_type": _action_field(first, "action_type", ""),
        "status": decision,
        "user_feedback": (user_feedback or "").strip() or None,
    }


def decision_log_entry(
    state: AgentSharedState, decision: str, user_feedback: str | None = None
) -> str:
    record = approval_record(state, decision, user_feedback)
    feedback = record["user_feedback"] or ""
    return f"{_DECISION_PREFIX}{record['status']}:{record['report_id']}:{feedback}"


def rejection_note(report_id: str, user_feedback: str | None = None) -> str:
    feedback = (user_feedback or "").strip() or "tanpa catatan"
    return f"{_REJECT_PREFIX}{report_id}:{feedback}"


def feedback_from_decision_log(state: AgentSharedState, decision: str) -> str:
    """Recover the user's note from the audit trail for the cancel node."""
    prefix = f"{_DECISION_PREFIX}{decision}:{state.report_id}:"
    for entry in reversed(state.error_log):
        if entry.startswith(prefix):
            return entry[len(prefix) :]
    return ""


def _edited_payload(user_feedback: str | None) -> dict[str, Any]:
    text = (user_feedback or "").strip()
    if not text:
        return {}
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _validate_actions(state: AgentSharedState) -> None:
    if not state.proposed_actions:
        raise ValueError("no proposed actions are waiting for approval")
    for action in state.proposed_actions:
        action_type = str(_action_field(action, "action_type", "") or "")
        requires = bool(_action_field(action, "requires_approval", True))
        if action_type in APPROVAL_REQUIRED_ACTIONS and not requires:
            raise ValueError(f"{action_type} cannot bypass human approval (BR-04)")


def apply_decision(
    state: AgentSharedState, decision: str, user_feedback: str | None = None
) -> dict[str, Any]:
    """Return the partial state update for a user decision (SRS:225)."""
    normalized = str(decision).strip().upper()
    if normalized not in DECISIONS:
        raise ValueError(f"decision must be one of {sorted(DECISIONS)}")
    if normalized == "MODIFIED" and not (user_feedback or "").strip():
        raise ValueError("MODIFIED requires user_feedback with edited parameters")

    _validate_actions(state)

    patch: dict[str, Any] = {"approval_status": normalized}
    if normalized == "MODIFIED":
        edited = _edited_payload(user_feedback)
        if edited:
            actions: list[dict[str, Any]] = []
            for index, action in enumerate(state.proposed_actions):
                item = (
                    action.model_dump()
                    if hasattr(action, "model_dump")
                    else dict(action)
                )
                if index == 0:
                    item["payload"] = {**(item.get("payload") or {}), **edited}
                actions.append(item)
            patch["proposed_actions"] = actions

    patch["error_log"] = [
        *state.error_log,
        decision_log_entry(state, normalized, user_feedback),
    ]
    return patch


def decision_is_logged(state: AgentSharedState, decision: str) -> bool:
    """Idempotency guard for a gate that was resumed without ``apply_decision``."""
    status = getattr(state.approval_status, "value", state.approval_status)
    marker = f"{_DECISION_PREFIX}{status}:{state.report_id}:"
    return any(entry.startswith(marker) for entry in state.error_log)
