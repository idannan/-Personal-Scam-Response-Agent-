"""Orchestrator agent: metadata-driven conditional routing (TASK-202).

Pure, deterministic logic — no LLM or tool calls. OCR and threat lookup
remain TASK-204/206. The decision is written into shared state so it is
persisted in checkpoints and visible to SSE/audit consumers (FSD:89-99).
"""

from __future__ import annotations

import re
from typing import Any

from models.state import AgentSharedState, RoutingDecision

_OCR_MIME_MARKERS = ("image/", "application/pdf", "wordprocessingml")
_OCR_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".pdf", ".docx")
_URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
_BANK_RE = re.compile(r"\b\d{8,20}\b")
_PHONE_RE = re.compile(r"(?:\+?62|0)8\d{6,12}\b")


def _has_ocr_evidence(state: AgentSharedState) -> bool:
    for item in state.evidence_list:
        mime = item.mime_type.lower()
        path = item.file_path.lower()
        if any(marker in mime for marker in _OCR_MIME_MARKERS):
            return True
        if path.endswith(_OCR_EXTENSIONS):
            return True
    return False


def _signals(state: AgentSharedState) -> tuple[list[str], list[str]]:
    """Return (urls, bank-or-phone entities) from fields and raw text."""
    raw_text = state.extracted_entities.raw_text
    urls = [value for value in state.extracted_entities.urls if value.strip()]
    urls.extend(_URL_RE.findall(raw_text))
    financial = [
        value
        for value in (
            *state.extracted_entities.bank_accounts,
            *state.extracted_entities.phone_numbers,
        )
        if value.strip()
    ]
    financial.extend(_BANK_RE.findall(raw_text))
    financial.extend(_PHONE_RE.findall(raw_text))
    return urls, financial


def decide_route(state: AgentSharedState) -> tuple[RoutingDecision, str]:
    """Choose the next node from evidence metadata and extracted entities.

    OCR-capable evidence has priority because SDD:221-226 makes the OCR
    node feed the verification node; an entity detected up-front can still
    shortcut directly to verification when no document needs parsing.
    """
    if _has_ocr_evidence(state):
        return (
            RoutingDecision.EVIDENCE_OCR,
            "evidence_metadata:image/pdf/docx",
        )

    urls, financial = _signals(state)
    if urls:
        return RoutingDecision.VERIFICATION, "extracted_entities:url"
    if financial:
        return RoutingDecision.VERIFICATION, "extracted_entities:bank_account_or_phone"
    return RoutingDecision.VERIFICATION, "no_signal:default_verification"


def orchestrator_node(state: AgentSharedState) -> dict[str, Any]:
    """LangGraph entry node; persists the routing decision."""
    if not state.thread_id:
        raise ValueError("thread_id is required to run an investigation")
    decision, reason = decide_route(state)
    return {"routing_decision": decision, "routing_reason": reason}
