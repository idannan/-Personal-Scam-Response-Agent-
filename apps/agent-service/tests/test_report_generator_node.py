"""TASK-209: report_generator_node wiring and end-to-end approval to PDF."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from graph import build_graph
from graph.dag import report_generator_node
from graph.hitl import approval_id
from main import app
from models.state import AgentSharedState

REPORT_ID = "report-209"


def make_state(**overrides) -> AgentSharedState:
    values = {
        "report_id": REPORT_ID,
        "user_id": "usr-209",
        "thread_id": REPORT_ID,
        "approval_status": "APPROVED",
        "error_log": [f"hitl_decision:APPROVED:{REPORT_ID}:setuju"],
        "risk_assessment": {"score": 88, "level": "HIGH", "confidence": 0.9},
    }
    values.update(overrides)
    return AgentSharedState(**values)


class ReportGeneratorNodeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch(
            "tools.pdf_report_tool._output_dir",
            return_value=Path(self.temp.name),
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_node_writes_url_checksum_and_audit(self) -> None:
        patch = report_generator_node(make_state())

        self.assertEqual(patch["pdf_report_url"], f"/api/v1/reports/{REPORT_ID}/download")
        self.assertEqual(len(patch["pdf_checksum"]), 64)
        self.assertTrue(
            any(entry.startswith("pdf_generated:") for entry in patch["error_log"])
        )
        self.assertTrue(Path(patch["error_log"][-1].split(":")[1]).exists())

    def test_node_is_idempotent(self) -> None:
        state = make_state(pdf_report_url=f"/api/v1/reports/{REPORT_ID}/download")
        self.assertEqual(report_generator_node(state), {})

    def test_node_logs_error_without_pdf_for_pending(self) -> None:
        state = make_state(approval_status="PENDING", error_log=[])

        patch = report_generator_node(state)
        self.assertTrue(any(e.startswith("pdf_report_error:") for e in patch["error_log"]))
        self.assertNotIn("pdf_report_url", patch)
        self.assertEqual(list(Path(self.temp.name).iterdir()), [])

    def test_end_to_end_approve_generates_pdf(self) -> None:
        client = TestClient(app)
        client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)
        client.app.state.graph = build_graph()

        config = {"configurable": {"thread_id": REPORT_ID}}
        client.app.state.graph.invoke(
            AgentSharedState(
                report_id=REPORT_ID,
                user_id="usr-209",
                thread_id=REPORT_ID,
            ),
            config,
        )
        response = client.post(
            f"/api/v1/investigations/{REPORT_ID}/approve",
            json={"approval_id": approval_id(REPORT_ID), "decision": "APPROVED"},
        )

        self.assertEqual(response.status_code, 200, response.text)
        final = client.app.state.graph.get_state(config).values
        self.assertEqual(final["pdf_report_url"], f"/api/v1/reports/{REPORT_ID}/download")
        self.assertEqual(len(final["pdf_checksum"]), 64)
        self.assertTrue(
            Path(f"{self.temp.name}/{REPORT_ID}.pdf").read_bytes().startswith(b"%PDF-")
        )


if __name__ == "__main__":
    unittest.main()
