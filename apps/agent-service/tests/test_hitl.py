"""TASK-208: HITL decision helpers and gate audit nodes (offline)."""

import json
import unittest

from graph.dag import audit_log_cancel_node, hitl_gate_node, response_mitigation_node
from graph.hitl import (
    apply_decision,
    approval_id,
    approval_record,
    decision_is_logged,
    feedback_from_decision_log,
    rejection_note,
)
from models.state import AgentSharedState

REPORT_ID = "rep-208"


def make_state(**overrides) -> AgentSharedState:
    values = {
        "report_id": REPORT_ID,
        "user_id": "usr-208",
        "thread_id": REPORT_ID,
    }
    values.update(overrides)
    return AgentSharedState(**values)


def proposed(**overrides) -> dict:
    value = {
        "action_id": f"act-{REPORT_ID}",
        "action_type": "GENERATE_REPORT",
        "payload": {},
        "requires_approval": True,
    }
    value.update(overrides)
    return value


class HitlTest(unittest.TestCase):
    def test_approval_id_is_deterministic(self) -> None:
        self.assertEqual(approval_id(REPORT_ID), f"app-{REPORT_ID}")

    def test_approved_decision_sets_status_and_audit_entry(self) -> None:
        state = make_state(proposed_actions=[proposed()])
        patch = apply_decision(state, "APPROVED")

        self.assertEqual(patch["approval_status"], "APPROVED")
        self.assertEqual(
            patch["error_log"], [f"hitl_decision:APPROVED:{REPORT_ID}:"]
        )

    def test_rejected_decision_sets_status(self) -> None:
        state = make_state(proposed_actions=[proposed()])
        patch = apply_decision(state, "REJECTED", "tidak jadi")

        self.assertEqual(patch["approval_status"], "REJECTED")
        self.assertIn("tidak jadi", patch["error_log"][0])

    def test_modified_merges_json_parameters_into_payload(self) -> None:
        state = make_state(proposed_actions=[proposed()])
        feedback = json.dumps({"recipients": ["bank-x"], "note": "ubah"} )
        patch = apply_decision(state, "MODIFIED", feedback)

        self.assertEqual(patch["approval_status"], "MODIFIED")
        merged = patch["proposed_actions"][0]["payload"]
        self.assertEqual(merged["recipients"], ["bank-x"])
        self.assertEqual(merged["note"], "ubah")

    def test_modified_plain_text_is_kept_as_note(self) -> None:
        state = make_state(proposed_actions=[proposed()])
        patch = apply_decision(state, "MODIFIED", "Tolong ubah penerima laporan")

        self.assertNotIn("proposed_actions", patch)
        self.assertIn("Tolong ubah penerima laporan", patch["error_log"][0])

    def test_modified_requires_feedback(self) -> None:
        state = make_state(proposed_actions=[proposed()])
        with self.assertRaisesRegex(ValueError, "MODIFIED requires user_feedback"):
            apply_decision(state, "MODIFIED")

    def test_invalid_decision_is_rejected(self) -> None:
        state = make_state(proposed_actions=[proposed()])
        with self.assertRaisesRegex(ValueError, "decision must be one of"):
            apply_decision(state, "MAYBE")

    def test_risky_action_without_approval_flag_is_rejected(self) -> None:
        state = make_state()
        state.proposed_actions = [proposed(requires_approval=False)]
        with self.assertRaisesRegex(ValueError, "BR-04"):
            apply_decision(state, "APPROVED")

    def test_response_drafts_blacklist_action_for_account(self) -> None:
        state = make_state(
            verification_results=[
                {
                    "source": "blacklist_db",
                    "entity": "1234567890",
                    "is_blacklisted": True,
                    "threat_score": 1.0,
                    "details": {"category": "Fake Transfer", "report_count": 5},
                }
            ],
            risk_assessment={"score": 85, "level": "HIGH"},
        )
        patch = response_mitigation_node(state)
        action = patch["proposed_actions"][0]

        self.assertEqual(action["action_type"], "GENERATE_REPORT_AND_BLACKLIST")
        self.assertTrue(action["requires_approval"])
        self.assertEqual(action["payload"]["entities"], ["1234567890"])
        self.assertEqual(action["payload"]["risk_score"], 85)

    def test_response_draft_is_idempotent(self) -> None:
        state = make_state(proposed_actions=[proposed()])
        self.assertEqual(response_mitigation_node(state), {})

    def test_gate_logs_decision_once(self) -> None:
        state = make_state()
        state.approval_status = "APPROVED"
        patch = hitl_gate_node(state)
        self.assertEqual(patch["error_log"], [f"hitl_decision:APPROVED:{REPORT_ID}:"])

        updated = state.apply_update(patch)
        self.assertTrue(decision_is_logged(updated, "APPROVED"))
        self.assertEqual(hitl_gate_node(updated), {})

    def test_cancel_logs_rejection_with_feedback_once(self) -> None:
        state = make_state(
            error_log=[f"hitl_decision:REJECTED:{REPORT_ID}:tidak setuju"]
        )
        patch = audit_log_cancel_node(state)

        self.assertEqual(
            patch["error_log"],
            [f"hitl_decision:REJECTED:{REPORT_ID}:tidak setuju",
             rejection_note(REPORT_ID, "tidak setuju")],
        )
        updated = state.apply_update(patch)
        self.assertEqual(audit_log_cancel_node(updated), {})

    def test_approval_record_is_a_persistence_payload(self) -> None:
        state = make_state(proposed_actions=[proposed()])
        record = approval_record(state, "APPROVED", "setuju")

        self.assertEqual(record["id"], f"app-{REPORT_ID}")
        self.assertEqual(record["report_id"], REPORT_ID)
        self.assertEqual(record["proposed_action_type"], "GENERATE_REPORT")
        self.assertEqual(record["status"], "APPROVED")
        self.assertEqual(record["user_feedback"], "setuju")

    def test_feedback_from_log_preserves_colons(self) -> None:
        state = make_state(
            error_log=[f"hitl_decision:REJECTED:{REPORT_ID}:a: b"]
        )
        self.assertEqual(
            feedback_from_decision_log(state, "REJECTED"), "a: b"
        )


if __name__ == "__main__":
    unittest.main()
