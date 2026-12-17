"""TASK-208: POST /api/v1/investigations/{report_id}/approve (offline)."""

import json
import unittest

from fastapi.testclient import TestClient

from graph import build_graph
from graph.hitl import approval_id
from main import app
from models.state import AgentSharedState

URL = "/api/v1/investigations/{report_id}/approve"


class ApproveEndpointTest(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.client.__enter__()
        self.graph = build_graph()
        self.client.app.state.graph = self.graph

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)

    def pause(self, report_id: str) -> dict:
        config = {"configurable": {"thread_id": report_id}}
        state = AgentSharedState(
            report_id=report_id, user_id="usr-208", thread_id=report_id
        )
        self.graph.invoke(state, config)
        return config

    def post(self, report_id: str, decision: str, **extra):
        body = {"approval_id": approval_id(report_id), "decision": decision}
        body.update(extra)
        return self.client.post(URL.format(report_id=report_id), json=body)

    def test_approve_resumes_pipeline(self) -> None:
        report_id = "report-approve"
        config = self.pause(report_id)

        response = self.post(report_id, "APPROVED")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["status"], "success")
        self.assertEqual(response.json()["investigation_status"], "processing")
        final = self.graph.get_state(config)
        self.assertEqual(final.next, ())
        self.assertEqual(final.values["approval_status"], "APPROVED")
        self.assertTrue(
            any(entry.startswith("hitl_decision:APPROVED:") for entry in final.values["error_log"])
        )

    def test_reject_resumes_to_audit_log(self) -> None:
        report_id = "report-reject"
        config = self.pause(report_id)

        response = self.post(report_id, "REJECTED", user_feedback="tidak jadi")

        self.assertEqual(response.status_code, 200, response.text)
        final = self.graph.get_state(config)
        self.assertEqual(final.next, ())
        self.assertEqual(final.values["approval_status"], "REJECTED")
        self.assertTrue(
            any(entry.startswith("hitl_rejected:") for entry in final.values["error_log"])
        )

    def test_modified_merges_parameters_before_resume(self) -> None:
        report_id = "report-modified"
        config = self.pause(report_id)

        response = self.post(
            report_id,
            "MODIFIED",
            user_feedback=json.dumps({"recipients": ["bank-x"]}),
        )

        self.assertEqual(response.status_code, 200, response.text)
        final = self.graph.get_state(config)
        self.assertEqual(final.values["approval_status"], "MODIFIED")
        payload = final.values["proposed_actions"][0]["payload"]
        self.assertEqual(payload["recipients"], ["bank-x"])

    def test_second_decision_is_conflict(self) -> None:
        report_id = "report-twice"
        self.pause(report_id)
        self.assertEqual(self.post(report_id, "APPROVED").status_code, 200)

        response = self.post(report_id, "REJECTED")
        self.assertEqual(response.status_code, 409)
        self.assertIn("already decided", response.json()["detail"])

    def test_unknown_report_is_not_found(self) -> None:
        response = self.client.post(
            URL.format(report_id="report-missing"),
            json={"approval_id": "app-report-missing", "decision": "APPROVED"},
        )
        self.assertEqual(response.status_code, 404)

    def test_invalid_decision_is_unprocessable(self) -> None:
        report_id = "report-invalid"
        self.pause(report_id)

        response = self.post(report_id, "MAYBE")
        self.assertEqual(response.status_code, 422)
        self.assertIn("decision must be one of", response.json()["detail"])

    def test_wrong_approval_id_is_conflict(self) -> None:
        report_id = "report-wrong-id"
        self.pause(report_id)

        response = self.client.post(
            URL.format(report_id=report_id),
            json={"approval_id": "app-other", "decision": "APPROVED"},
        )
        self.assertEqual(response.status_code, 409)
        self.assertIn("approval_id", response.json()["detail"])

    def test_unknown_body_field_is_unprocessable(self) -> None:
        report_id = "report-extra"
        self.pause(report_id)

        response = self.client.post(
            URL.format(report_id=report_id),
            json={
                "approval_id": approval_id(report_id),
                "decision": "APPROVED",
                "unexpected": True,
            },
        )
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
