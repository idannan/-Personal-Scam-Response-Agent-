"""Deterministic classification & risk scoring for PULIH (TASK-207).

Contract: FSD:111-121 (score 0-100 and four levels), FSD BR-03 (FSD:267 —
factual threat-lookup evidence weighs 70% vs text inference), SRS:251/255/329,
and PRD:197-205. No LLM, database or API is called here: a reproducible score
makes the indicators shown to the user (US-03) auditable.

Helpers are pure so tests stay offline. ``classification_risk_node`` in
``dag.py`` converts their results into a partial state update.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from models.state import (
    AgentSharedState,
    Classification,
    RiskAssessmentState,
    RiskLevel,
    VerificationResult,
)

PHISHING = "phishing"
FAKE_TRANSFER = "fake_transfer"
INVESTMENT_SCAM = "investment_scam"
MALICIOUS_APK = "malicious_apk"
NEUTRAL = "netral"
UNKNOWN = "UNKNOWN"

FACTUAL_WEIGHT = 70
TEXT_WEIGHT_CAP = 30
_MAX_DETAIL_LENGTH = 160
_UNVERIFIED_CATEGORIES = frozenset({"unverified", ""})

# (needle in threat-lookup category, canonical classification)
_VERIFICATION_CATEGORY_MAP = (
    ("phishing", PHISHING),
    ("safe browsing", PHISHING),
    ("transfer", FAKE_TRANSFER),
    ("invest", INVESTMENT_SCAM),
    ("apk", MALICIOUS_APK),
    ("malware", MALICIOUS_APK),
)


@dataclass(frozen=True)
class _Rule:
    category: str
    indicator: str
    points: int
    pattern: re.Pattern[str]


# Ordered for readable indicators; dominance is decided by ``points``.
_RULES: tuple[_Rule, ...] = (
    _Rule(
        PHISHING,
        "Pesan meminta kode OTP/kata sandi atau login",
        15,
        re.compile(r"\b(otp|kata sandi|password|login|verifikasi akun)\b", re.I),
    ),
    _Rule(
        PHISHING,
        "Pesan memuat tautan yang perlu diverifikasi",
        10,
        re.compile(r"https?://|www\.|\blink\b", re.I),
    ),
    _Rule(
        FAKE_TRANSFER,
        "Pesan memuat instruksi transfer atau pembayaran",
        12,
        re.compile(r"\b(transfer|rekening|struk|pembayaran|virtual account)\b", re.I),
    ),
    _Rule(
        INVESTMENT_SCAM,
        "Pesan menjanjikan profit investasi di luar kewajaran",
        15,
        re.compile(
            r"\b(investasi|investment|modal|profit|return|trading|bitcoin|crypto)\b",
            re.I,
        ),
    ),
    _Rule(
        MALICIOUS_APK,
        "Pesan mengajak mengunduh atau memasang APK di luar toko resmi",
        12,
        re.compile(r"\b(apk|unduh aplikasi|download aplikasi|install aplikasi)\b", re.I),
    ),
    _Rule(
        FAKE_TRANSFER,
        "Pesan menekan korban untuk segera bertindak atau merahasiakannya",
        8,
        re.compile(r"\b(segera|terbatas|hari ini|jangan kasih tahu|rahasia)\b", re.I),
    ),
)


def _raw_text(state: AgentSharedState) -> str:
    return state.extracted_entities.raw_text or ""


def _matched_rules(state: AgentSharedState) -> list[_Rule]:
    text = _raw_text(state)
    if not text.strip():
        return []
    return [rule for rule in _RULES if rule.pattern.search(text)]


def _details(result: VerificationResult) -> dict[str, Any]:
    details = result.details
    return details if isinstance(details, dict) else {}


def _is_conclusive(result: VerificationResult) -> bool:
    details = _details(result)
    category = str(details.get("category") or "").strip().lower()
    return not details.get("error") and category not in _UNVERIFIED_CATEGORIES


def _verification_category(result: VerificationResult) -> str:
    category = str(_details(result).get("category") or "").strip().lower()
    for needle, mapped in _VERIFICATION_CATEGORY_MAP:
        if needle in category:
            return mapped
    return PHISHING if result.source == "safe_browsing" else FAKE_TRANSFER


def _safe_int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def classify_threat(state: AgentSharedState) -> Classification:
    """Return the threat category; keep a meaningful existing classification.

    Preserving ``netral`` matters: the conflict resolver (TASK-202/SRS:341)
    must still see the contradiction against a blacklisted URL.
    """
    existing = state.classification.category.strip()
    if existing and existing.upper() != "UNKNOWN":
        return state.classification

    blacklisted = [item for item in state.verification_results if item.is_blacklisted]
    if blacklisted:
        return Classification(category=_verification_category(blacklisted[0]), confidence=0.9)

    rules = sorted(_matched_rules(state), key=lambda rule: -rule.points)
    if rules:
        confidence = min(0.8, 0.5 + 0.1 * len({rule.category for rule in rules}))
        return Classification(category=rules[0].category, confidence=confidence)
    if _raw_text(state).strip():
        return Classification(category=NEUTRAL, confidence=0.5)
    return Classification(category=UNKNOWN, confidence=0.0)


def build_indicators(state: AgentSharedState) -> list[str]:
    """Compose transparent, human-readable reasons (FSD:121, US-03)."""
    indicators: list[str] = []
    for result in state.verification_results:
        details = _details(result)
        category = str(details.get("category") or "").strip()
        if result.is_blacklisted:
            if result.source == "safe_browsing":
                indicators.append(
                    f"Domain {result.entity} terdeteksi {category or 'ancaman'} "
                    f"oleh {result.source} (skor ancaman {result.threat_score:.2f})"
                )
            else:
                indicators.append(
                    f"Nomor {result.entity} masuk blacklist "
                    f"({category or 'Scam'}, {_safe_int(details.get('report_count'))} laporan)"
                )
        elif details.get("error") or category.lower() in _UNVERIFIED_CATEGORIES:
            reason = str(details.get("error") or "sumber tidak tersedia")
            indicators.append(
                f"Reputasi {result.entity} belum terverifikasi: "
                f"{reason[:_MAX_DETAIL_LENGTH]}"
            )
        elif result.source == "safe_browsing":
            indicators.append(
                f"Tautan {result.entity} dinyatakan aman oleh {result.source}"
            )

    for rule in _matched_rules(state):
        if rule.indicator not in indicators:
            indicators.append(rule.indicator)
    if not indicators:
        indicators.append("Belum cukup bukti teknis untuk menentukan risiko")
    return indicators


def compute_risk(state: AgentSharedState) -> RiskAssessmentState:
    """Score 0-100 using 70 points of facts and at most 30 of text inference."""
    current = state.risk_assessment
    if current.level != RiskLevel.UNDETERMINED:
        return current

    blacklisted = any(item.is_blacklisted for item in state.verification_results)
    conclusive = any(_is_conclusive(item) for item in state.verification_results)
    rules = _matched_rules(state)
    text_points = min(TEXT_WEIGHT_CAP, sum(rule.points for rule in rules))
    score = min(100, (FACTUAL_WEIGHT if blacklisted else 0) + text_points)

    has_evidence = blacklisted or conclusive or bool(rules)
    if not has_evidence:
        level = RiskLevel.UNDETERMINED
        score = 0
    elif score >= 61:
        level = RiskLevel.HIGH
    elif score >= 26:
        level = RiskLevel.MEDIUM
    else:
        level = RiskLevel.LOW

    if blacklisted:
        confidence = 0.9
    elif conclusive:
        confidence = 0.85
    elif rules:
        confidence = 0.6
    elif _raw_text(state).strip():
        confidence = 0.2
    else:
        confidence = 0.0

    indicators = build_indicators(state)
    if level is RiskLevel.UNDETERMINED:
        summary = "Belum cukup bukti teknis atau indikator teks untuk menilai risiko."
    else:
        summary = (
            f"Skor risiko {score}/100 ({level.value}) dari {len(indicators)} indikator. "
            "Temuan verifikasi teknis berbobot 70% sesuai hierarki bukti."
        )
    return RiskAssessmentState(
        score=score,
        level=level,
        confidence=confidence,
        indicators=indicators,
        summary=summary,
    )
