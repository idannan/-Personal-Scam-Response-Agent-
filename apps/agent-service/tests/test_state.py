"""TASK-106: unit tests for the agent shared-state contract (stdlib only)."""

import json
import unittest

from pydantic import ValidationError

from models.state import (
    AgentSharedState,
    ApprovalStatus,
    ExtractedEntities,
    ProposedAction,
    RiskAssessmentState,
    RiskLevel,
    VerificationResult,
)


class StateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.state = AgentSharedState(report_id="rep-1", user_id="usr-1")

    def test_defaults_follow_spec(self) -> None:
        self.assertEqual(self.state.version, "v1.0")
        self.assertEqual(self.state.approval_status, ApprovalStatus.PENDING)
        self.assertEqual(self.state.extracted_entities, ExtractedEntities())
        self.assertEqual(self.state.risk_assessment.level, RiskLevel.UNDETERMINED)
        self.assertEqual(self.state.risk_assessment.score, 0)
        self.assertEqual(self.state.proposed_actions, [])
        self.assertEqual(self.state.evidence_list, [])

    def test_extracted_entities_include_optional_names(self) -> None:
        entities = ExtractedEntities(
            bank_accounts=["1234567890"],
            names=["Budi", "BCA"],
            raw_text="Transfer ke BCA",
        )
        self.assertEqual(entities.names, ["Budi", "BCA"])
        self.assertEqual(ExtractedEntities().names, [])
        decoded = ExtractedEntities.model_validate_json(entities.model_dump_json())
        self.assertEqual(decoded, entities)

    def test_risk_bounds_and_enums(self) -> None:
        with self.assertRaises(ValidationError):
            RiskAssessmentState(score=101)
        with self.assertRaises(ValidationError):
            RiskAssessmentState(confidence=1.5)
        with self.assertRaises(ValidationError):
            RiskAssessmentState(level="CRITICAL")
        with self.assertRaises(ValidationError):
            AgentSharedState(report_id="r", user_id="u", approval_status="UNKNOWN")

    def test_threat_score_is_unit_interval(self) -> None:
        with self.assertRaises(ValidationError):
            VerificationResult(
                source="blacklist", entity="1", is_blacklisted=True, threat_score=2.0
            )

    def test_risky_action_requires_approval(self) -> None:
        with self.assertRaises(ValidationError):
            ProposedAction(
                action_id="a1",
                action_type="GENERATE_REPORT_AND_BLACKLIST",
                payload={},
                requires_approval=False,
            )
        safe = ProposedAction(
            action_id="a2", action_type="SEND_NOTIF", payload={}, requires_approval=False
        )
        self.assertFalse(safe.requires_approval)

    def test_unknown_keys_are_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            AgentSharedState(report_id="r", user_id="u", typooo="x")

    def test_version_format(self) -> None:
        self.assertEqual(
            AgentSharedState(report_id="r", user_id="u", version="v1.1").version,
            "v1.1",
        )
        with self.assertRaises(ValidationError):
            AgentSharedState(report_id="r", user_id="u", version="1.1")

    def test_apply_update_returns_new_validated_state(self) -> None:
        patch = {
            "version": "v1.1",
            "extracted_entities": {"bank_accounts": ["1234567890"]},
            "risk_assessment": {"score": 85, "level": "HIGH"},
        }
        updated = self.state.apply_update(patch)
        self.assertIsNot(updated, self.state)
        self.assertEqual(self.state.version, "v1.0")
        self.assertEqual(self.state.risk_assessment.score, 0)
        self.assertEqual(updated.version, "v1.1")
        self.assertEqual(updated.extracted_entities.bank_accounts, ["1234567890"])
        self.assertEqual(updated.risk_assessment.level, RiskLevel.HIGH)
        self.assertEqual(updated.risk_assessment.confidence, 0.0)
        with self.assertRaises(ValidationError):
            self.state.apply_update({"risk_assessment": {"score": 200}})
        with self.assertRaises(TypeError):
            self.state.apply_update(["not", "a", "dict"])

    def test_json_round_trip(self) -> None:
        state = self.state.apply_update(
            {
                "verification_results": [
                    {
                        "source": "blacklist",
                        "entity": "https://scam.example",
                        "is_blacklisted": True,
                        "threat_score": 0.95,
                    }
                ],
                "approval_status": "APPROVED",
            }
        )
        decoded = AgentSharedState.model_validate_json(state.model_dump_json())
        self.assertEqual(decoded, state)
        self.assertEqual(json.loads(state.model_dump_json())["approval_status"], "APPROVED")


if __name__ == "__main__":
    unittest.main()
