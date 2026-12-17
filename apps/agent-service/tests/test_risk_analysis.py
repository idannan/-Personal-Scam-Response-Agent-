"""TASK-207: classification & risk scoring (offline; no LLM/API/DB)."""

import unittest

from graph import CLASSIFICATION_RISK, CONFLICT_RESOLVER, build_graph
from graph.dag import classification_risk_node
from graph.risk_analysis import (
    FACTUAL_WEIGHT,
    FAKE_TRANSFER,
    INVESTMENT_SCAM,
    MALICIOUS_APK,
    NEUTRAL,
    PHISHING,
    TEXT_WEIGHT_CAP,
    UNKNOWN,
)
from models.state import AgentSharedState, RiskLevel

URL = "https://scam.example"
ACCOUNT = "1234567890"


def make_state(**overrides) -> AgentSharedState:
    values = {
        "report_id": "rep-207",
        "user_id": "usr-207",
        "thread_id": "thread-207",
    }
    values.update(overrides)
    return AgentSharedState(**values)


def verification(
    entity: str,
    source: str = "safe_browsing",
    blacklisted: bool = True,
    score: float = 0.95,
    **details,
) -> dict:
    return {
        "source": source,
        "entity": entity,
        "is_blacklisted": blacklisted,
        "threat_score": score,
        "details": details,
    }


class RiskAnalysisTest(unittest.TestCase):
    def test_blacklisted_url_scores_high_with_technical_indicator(self) -> None:
        state = make_state(
            verification_results=[
                verification(URL, category="Phishing Link", report_count=0)
            ]
        )
        updated = state.apply_update(classification_risk_node(state))
        risk = updated.risk_assessment
        joined = " ".join(risk.indicators)

        self.assertEqual(risk.level, RiskLevel.HIGH)
        self.assertEqual(risk.score, FACTUAL_WEIGHT)
        self.assertIn(URL, joined)
        self.assertIn("Phishing Link", joined)
        self.assertEqual(updated.classification.category, PHISHING)
        self.assertLessEqual(risk.confidence, 1.0)

    def test_blacklisted_account_uses_report_count_in_indicator(self) -> None:
        state = make_state(
            verification_results=[
                verification(
                    ACCOUNT,
                    source="blacklist_db",
                    score=1.0,
                    category="Fake Transfer",
                    report_count=5,
                )
            ]
        )
        updated = state.apply_update(classification_risk_node(state))

        self.assertEqual(updated.risk_assessment.level, RiskLevel.HIGH)
        self.assertIn("5 laporan", " ".join(updated.risk_assessment.indicators))
        self.assertEqual(updated.classification.category, FAKE_TRANSFER)

    def test_clean_url_is_low_and_confidence_is_separate(self) -> None:
        state = make_state(
            verification_results=[
                verification(
                    "https://clean.example",
                    blacklisted=False,
                    score=0.05,
                    category="Clean",
                    report_count=0,
                )
            ]
        )
        updated = state.apply_update(classification_risk_node(state))
        risk = updated.risk_assessment

        self.assertLessEqual(risk.score, 25)
        self.assertEqual(risk.level, RiskLevel.LOW)
        self.assertGreater(risk.confidence, 0.0)
        self.assertIn("aman", " ".join(risk.indicators).lower())

    def test_text_only_signals_produce_medium_risk(self) -> None:
        state = make_state(
            extracted_entities={
                "raw_text": "Login dan masukkan OTP di link berikut, transfer segera ke rekening kami."
            }
        )
        updated = state.apply_update(classification_risk_node(state))
        risk = updated.risk_assessment

        self.assertEqual(risk.level, RiskLevel.MEDIUM)
        self.assertGreaterEqual(risk.score, 26)
        self.assertLessEqual(risk.score, 60)
        self.assertEqual(updated.classification.category, PHISHING)
        self.assertIn("OTP", " ".join(risk.indicators))

    def test_no_evidence_is_undetermined(self) -> None:
        state = make_state()
        updated = state.apply_update(classification_risk_node(state))
        risk = updated.risk_assessment

        self.assertEqual(risk.level, RiskLevel.UNDETERMINED)
        self.assertEqual(risk.score, 0)
        self.assertEqual(risk.confidence, 0.0)
        self.assertEqual(updated.classification.category, UNKNOWN)
        self.assertIn("Belum cukup bukti", " ".join(risk.indicators))

    def test_factual_evidence_dominates_and_text_is_capped(self) -> None:
        state = make_state(
            extracted_entities={
                "raw_text": (
                    "Login OTP link transfer rekening investasi profit APK segera"
                )
            },
            verification_results=[
                verification(URL, category="Phishing Link", report_count=0)
            ],
        )
        risk = state.apply_update(classification_risk_node(state)).risk_assessment

        self.assertEqual(risk.score, FACTUAL_WEIGHT + TEXT_WEIGHT_CAP)
        self.assertEqual(risk.score, 100)
        self.assertEqual(risk.level, RiskLevel.HIGH)

    def test_unverified_result_is_not_treated_as_clean(self) -> None:
        state = make_state(
            verification_results=[
                verification(
                    URL,
                    blacklisted=False,
                    score=0.0,
                    category="Unverified",
                    error="timeout",
                )
            ]
        )
        updated = state.apply_update(classification_risk_node(state))
        risk = updated.risk_assessment

        self.assertEqual(risk.level, RiskLevel.UNDETERMINED)
        self.assertEqual(risk.score, 0)
        self.assertIn("belum terverifikasi", " ".join(risk.indicators).lower())

    def test_existing_classification_is_preserved_for_conflict_resolver(self) -> None:
        state = make_state(
            classification={"category": "netral", "confidence": 0.8},
            verification_results=[
                verification(URL, category="Phishing Link", report_count=0)
            ],
        )
        patch = classification_risk_node(state)

        self.assertNotIn("classification", patch)
        self.assertEqual(
            state.apply_update(patch).classification.category, "netral"
        )

    def test_existing_risk_assessment_is_not_recomputed(self) -> None:
        state = make_state(
            classification={"category": "netral", "confidence": 0.8},
            verification_results=[
                verification(URL, category="Phishing Link", report_count=0)
            ],
            risk_assessment={
                "score": 20,
                "level": "LOW",
                "confidence": 0.9,
                "indicators": ["indikator awal"],
                "summary": "Ringkasan awal.",
            },
        )
        self.assertEqual(classification_risk_node(state), {})

    def test_investment_and_apk_categories(self) -> None:
        cases = (
            ("Investasi modal dengan profit tinggi", INVESTMENT_SCAM),
            ("Unduh aplikasi APK versi khusus", MALICIOUS_APK),
        )
        for text, expected in cases:
            with self.subTest(text=text):
                state = make_state(extracted_entities={"raw_text": text})
                updated = state.apply_update(classification_risk_node(state))
                self.assertEqual(updated.classification.category, expected)

    def test_node_is_idempotent_after_update(self) -> None:
        state = make_state(
            extracted_entities={"raw_text": "Masukkan OTP segera di link ini"}
        )
        updated = state.apply_update(classification_risk_node(state))
        self.assertEqual(classification_risk_node(updated), {})

    def test_graph_still_routes_conflict_after_risk_node(self) -> None:
        graph = build_graph()
        cfg = {"configurable": {"thread_id": "thread-207-risk"}}
        state = make_state(
            thread_id="thread-207-risk",
            classification={"category": "netral", "confidence": 0.8},
            verification_results=[
                verification(URL, category="Phishing Link", report_count=0)
            ],
            risk_assessment={
                "score": 20,
                "level": "LOW",
                "confidence": 0.9,
                "indicators": ["indikator awal"],
                "summary": "Ringkasan awal.",
            },
        )
        seen: list[str] = []
        for update in graph.stream(state, cfg, stream_mode="updates"):
            seen.extend(update.keys())

        self.assertIn(CLASSIFICATION_RISK, seen)
        self.assertIn(CONFLICT_RESOLVER, seen)


if __name__ == "__main__":
    unittest.main()
