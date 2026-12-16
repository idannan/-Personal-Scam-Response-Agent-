"""Conflict resolver node (SRS:333-341).

When factual verification (blacklist / Safe Browsing) contradicts a neutral
text classification, the evidence hierarchy wins: risk is raised to HIGH,
confidence is lowered, and a transparent note is appended to the summary.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from models.state import AgentSharedState

_NEUTRAL_CATEGORIES = frozenset(
    {"netral", "neutral", "safe", "legitimate", "normal", "low_risk", "aman"}
)
_CONFLICT_INDICATOR = "Domain terverifikasi blacklist (bobot bukti teknis tertinggi)"
_CONFLICT_NOTE = (
    "Conflict resolver: verifikasi teknis menemukan domain blacklist sementara "
    "klasifikasi teks menyatakan netral. Sesuai hierarki bukti, risiko dinaikkan "
    "ke HIGH dan confidence diturunkan karena data kontradiktif."
)


def _is_url_entity(value: str) -> bool:
    candidate = value.strip().lower()
    if not candidate or " " in candidate:
        return False
    if candidate.startswith(("http://", "https://", "www.")):
        return True
    host = urlparse(candidate).netloc or candidate
    return "." in host


def detect_conflict(state: AgentSharedState) -> bool:
    """True when a blacklisted URL/domain contradicts a neutral classification."""
    if state.conflict_resolved:
        return False
    if state.classification.category.strip().lower() not in _NEUTRAL_CATEGORIES:
        return False
    return any(
        result.is_blacklisted and _is_url_entity(result.entity)
        for result in state.verification_results
    )


def resolve_conflict_node(state: AgentSharedState) -> dict[str, Any]:
    """Apply the SRS:341 resolution to risk assessment (idempotent)."""
    if not detect_conflict(state):
        return {}

    current = state.risk_assessment
    indicators = list(current.indicators)
    if _CONFLICT_INDICATOR not in indicators:
        indicators.append(_CONFLICT_INDICATOR)

    summary = current.summary.strip()
    resolved_summary = f"{summary}\n{_CONFLICT_NOTE}" if summary else _CONFLICT_NOTE

    return {
        "risk_assessment": {
            "score": max(current.score, 61),
            "level": "HIGH",
            "confidence": min(current.confidence, 0.5),
            "indicators": indicators,
            "summary": resolved_summary,
        },
        "conflict_resolved": True,
        "conflict_note": _CONFLICT_NOTE,
    }
