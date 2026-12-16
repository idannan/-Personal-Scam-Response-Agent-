"""TASK-202: SRS:333-341 conflict resolution node."""

import unittest

from graph import CONFLICT_RESOLVER, RESPONSE_MITIGATION, build_graph, detect_conflict, resolve_conflict_node
from models.state import AgentSharedState, RiskLevel


def conflicting_state(**overrides) -> AgentSharedState:
    values = {
        "report_id": "rep-conflict",
        "user_id": "usr-conflict",
        "thread_id": "thread-conflict",
        "classification": {"category": "netral", "confidence": 0.8},
        "verification_results": [
            {
                "source": "safe_browsing",
                "entity": "https://scam.example",
                "is_blacklisted": True,
                "threat_score": 0.95,
            }
        ],
        "risk_assessment": {
            "score": 20,
            "level": "LOW",
            "confidence": 0.9,
            "indicators": ["indikator awal"],
            "summary": "Ringkasan awal.",
        },
    }
    values.update(overrides)
    return AgentSharedState(**values)


class ConflictTest(unittest.TestCase):
    def test_detects_blacklisted_domain_vs_neutral_classification(self) -> None:
        self.assertTrue(detect_conflict(conflicting_state()))

    def test_no_conflict_for_non_neutral_classification(self) -> None:
        state = conflicting_state(
            classification={"category": "phishing", "confidence": 0.9}
        )
        self.assertFalse(detect_conflict(state))

    def test_no_conflict_without_blacklist(self) -> None:
        results = [
            {
                "source": "safe_browsing",
                "entity": "https://scam.example",
                "is_blacklisted": False,
                "threat_score": 0.1,
            }
        ]
        self.assertFalse(detect_conflict(conflicting_state(verification_results=results)))

    def test_no_conflict_for_blacklisted_account_not_url(self) -> None:
        results = [
            {
                "source": "blacklist_db",
                "entity": "1234567890",
                "is_blacklisted": True,
                "threat_score": 0.9,
            }
        ]
        self.assertFalse(detect_conflict(conflicting_state(verification_results=results)))

    def test_resolution_applies_evidence_hierarchy(self) -> None:
        state = conflicting_state()
        patch = resolve_conflict_node(state)
        risk = patch["risk_assessment"]
        self.assertEqual(risk["level"], "HIGH")
        self.assertGreaterEqual(risk["score"], 61)
        self.assertLessEqual(risk["confidence"], 0.5)
        self.assertIn("indikator awal", risk["indicators"])
        self.assertTrue(any("blacklist" in item for item in risk["indicators"]))
        self.assertIn("Ringkasan awal.", risk["summary"])
        self.assertIn("Conflict resolver", risk["summary"])
        self.assertTrue(patch["conflict_resolved"])
        self.assertIn("Conflict resolver", patch["conflict_note"])

    def test_resolution_is_idempotent(self) -> None:
        state = conflicting_state().apply_update(resolve_conflict_node(conflicting_state()))
        self.assertFalse(detect_conflict(state))
        self.assertEqual(resolve_conflict_node(state), {})

    def test_graph_routes_conflict_before_response(self) -> None:
        graph = build_graph()
        seen: list[str] = []
        for update in graph.stream(
            conflicting_state(),
            {"configurable": {"thread_id": "thread-conflict-graph"}},
            stream_mode="updates",
        ):
            seen.extend(update.keys())
        self.assertIn(CONFLICT_RESOLVER, seen)
        self.assertLess(seen.index(CONFLICT_RESOLVER), seen.index(RESPONSE_MITIGATION))

        risk = graph.get_state(
            {"configurable": {"thread_id": "thread-conflict-graph"}}
        ).values["risk_assessment"]
        level = risk.get("level") if isinstance(risk, dict) else risk.level
        self.assertEqual(level, RiskLevel.HIGH)


if __name__ == "__main__":
    unittest.main()
