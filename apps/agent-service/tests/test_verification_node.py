"""TASK-206: verification node writes threat lookups into shared state."""

import unittest
from unittest.mock import call, patch

from graph import CONFLICT_RESOLVER, VERIFICATION, build_graph
from graph.dag import verification_node
from models.state import AgentSharedState

URL = "https://scam.example"
ACCOUNT = "1234567890"
PHONE = "081234567890"


def make_state(**overrides) -> AgentSharedState:
    values = {
        "report_id": "rep-206",
        "user_id": "usr-206",
        "thread_id": "thread-206",
    }
    values.update(overrides)
    return AgentSharedState(**values)


def lookup_result(entity: str, source: str, blacklisted: bool, score: float) -> dict:
    return {
        "entity": entity,
        "source": source,
        "is_blacklisted": blacklisted,
        "threat_score": score,
        "category": "Phishing Link" if blacklisted else "Clean",
        "report_count": 0,
    }


class VerificationNodeTest(unittest.TestCase):
    def test_collects_results_for_all_entity_types(self) -> None:
        current = make_state(
            extracted_entities={
                "urls": [URL],
                "bank_accounts": [ACCOUNT],
                "phone_numbers": [PHONE],
            }
        )
        patches = [
            lookup_result(URL, "safe_browsing", True, 0.95),
            lookup_result(ACCOUNT, "blacklist_db", True, 1.0),
            lookup_result(PHONE, "blacklist_db", False, 0.0),
        ]
        with patch("graph.dag.threat_lookup_tool") as tool:
            tool.invoke.side_effect = patches
            patch_result = verification_node(current)

        updated = current.apply_update(patch_result)
        self.assertEqual(
            tool.invoke.call_args_list,
            [
                call({"entity_type": "url", "entity_value": URL}),
                call({"entity_type": "bank_account", "entity_value": ACCOUNT}),
                call({"entity_type": "phone", "entity_value": PHONE}),
            ],
        )
        self.assertEqual(len(updated.verification_results), 3)
        self.assertEqual(
            [item.source for item in updated.verification_results],
            ["safe_browsing", "blacklist_db", "blacklist_db"],
        )
        self.assertTrue(updated.verification_results[0].is_blacklisted)
        self.assertEqual(updated.error_log, [])

    def test_existing_and_duplicate_entities_are_skipped(self) -> None:
        existing = lookup_result(URL, "safe_browsing", True, 0.95)
        current = make_state(
            extracted_entities={"urls": [URL, URL]},
            verification_results=[
                {
                    "source": existing["source"],
                    "entity": existing["entity"],
                    "is_blacklisted": existing["is_blacklisted"],
                    "threat_score": existing["threat_score"],
                }
            ],
        )
        with patch("graph.dag.threat_lookup_tool") as tool:
            self.assertEqual(verification_node(current), {})
        tool.invoke.assert_not_called()

    def test_lookup_error_is_logged_but_result_is_kept(self) -> None:
        current = make_state(extracted_entities={"urls": [URL]})
        failed = lookup_result(URL, "safe_browsing", False, 0.0)
        failed.update({"category": "Unverified", "error": "boom"})
        with patch("graph.dag.threat_lookup_tool") as tool:
            tool.invoke.return_value = failed
            patch_result = verification_node(current)

        updated = current.apply_update(patch_result)
        self.assertEqual(
            updated.error_log,
            [f"verification_error:{URL}: boom"],
        )
        self.assertEqual(len(updated.verification_results), 1)
        self.assertEqual(updated.verification_results[0].details["error"], "boom")

    def test_graph_verification_can_trigger_conflict_resolver(self) -> None:
        graph = build_graph()
        cfg = {"configurable": {"thread_id": "thread-206-graph"}}
        current = make_state(
            thread_id="thread-206-graph",
            extracted_entities={"urls": [URL]},
            classification={"category": "netral", "confidence": 0.8},
        )
        blacklisted = lookup_result(URL, "safe_browsing", True, 0.95)
        with patch("graph.dag.threat_lookup_tool") as tool:
            tool.invoke.return_value = blacklisted
            seen: list[str] = []
            for update in graph.stream(current, cfg, stream_mode="updates"):
                seen.extend(update.keys())

        self.assertIn(VERIFICATION, seen)
        self.assertIn(CONFLICT_RESOLVER, seen)
        risk = graph.get_state(cfg).values["risk_assessment"]
        level = getattr(risk, "level", risk.get("level") if isinstance(risk, dict) else risk)
        self.assertEqual(getattr(level, "value", level), "HIGH")


if __name__ == "__main__":
    unittest.main()
