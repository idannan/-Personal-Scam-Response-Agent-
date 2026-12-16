"""TASK-201: DAG topology, conditional routing and HITL pause/resume."""

import unittest

from fastapi.testclient import TestClient

from graph import (
    AUDIT_LOG_CANCEL,
    EVIDENCE_OCR,
    HITL_GATE,
    NODE_NAMES,
    REPORT_GENERATOR,
    build_graph,
    topology,
)
from main import app
from models.state import AgentSharedState, ApprovalStatus


def make_state(**overrides) -> AgentSharedState:
    values = {
        "report_id": "rep-201",
        "user_id": "usr-201",
        "thread_id": "thread-201",
    }
    values.update(overrides)
    return AgentSharedState(**values)


def config(thread_id: str = "thread-201") -> dict:
    return {"configurable": {"thread_id": thread_id}}


def node_sequence(graph, state, cfg) -> list[str]:
    seen: list[str] = []
    for update in graph.stream(state, cfg, stream_mode="updates"):
        seen.extend(update.keys())
    return seen


class GraphTest(unittest.TestCase):
    def test_topology_contains_all_spec_nodes(self) -> None:
        graph = build_graph()
        registered = set(graph.get_graph().nodes)
        for node in NODE_NAMES:
            self.assertIn(node, registered)
        self.assertEqual(topology()["interrupt_before"], [HITL_GATE])
        self.assertEqual(len(topology()["edges"]), 13)

    def test_missing_thread_id_is_rejected(self) -> None:
        graph = build_graph()
        with self.assertRaisesRegex(ValueError, "thread_id is required"):
            graph.invoke(make_state(thread_id=""), config("thread-empty"))

    def test_no_evidence_skips_ocr_and_pauses_at_gate(self) -> None:
        graph = build_graph()
        cfg = config("thread-no-evidence")
        seen = node_sequence(graph, make_state(), cfg)
        self.assertNotIn(EVIDENCE_OCR, seen)
        self.assertIn("__interrupt__", seen)
        self.assertNotIn(REPORT_GENERATOR, seen)

        paused = graph.get_state(cfg)
        self.assertEqual(paused.next, (HITL_GATE,))
        self.assertEqual(paused.values["approval_status"], ApprovalStatus.PENDING)
        actions = paused.values["proposed_actions"]
        self.assertEqual(len(actions), 1)
        first = actions[0]
        requires_approval = (
            first.get("requires_approval")
            if isinstance(first, dict)
            else first.requires_approval
        )
        self.assertTrue(requires_approval)

    def test_image_evidence_routes_through_ocr(self) -> None:
        graph = build_graph()
        seen = node_sequence(
            graph,
            make_state(
                evidence_list=[
                    {
                        "file_path": "/tmp/struk.png",
                        "sha256": "a" * 64,
                        "mime_type": "image/png",
                    }
                ]
            ),
            config("thread-image"),
        )
        self.assertIn(EVIDENCE_OCR, seen)
        self.assertLess(seen.index(EVIDENCE_OCR), seen.index("verification"))

    def test_approval_resumes_to_report_generator(self) -> None:
        graph = build_graph()
        cfg = config("thread-approved")
        graph.invoke(make_state(), cfg)
        graph.update_state(cfg, {"approval_status": "APPROVED"})
        seen = node_sequence(graph, None, cfg)
        self.assertIn(HITL_GATE, seen)
        self.assertIn(REPORT_GENERATOR, seen)
        self.assertNotIn(AUDIT_LOG_CANCEL, seen)
        self.assertEqual(graph.get_state(cfg).next, ())
        self.assertEqual(
            graph.get_state(cfg).values["approval_status"], ApprovalStatus.APPROVED
        )

    def test_rejection_resumes_to_audit_log(self) -> None:
        graph = build_graph()
        cfg = config("thread-rejected")
        graph.invoke(make_state(), cfg)
        graph.update_state(cfg, {"approval_status": "REJECTED"})
        seen = node_sequence(graph, None, cfg)
        self.assertIn(AUDIT_LOG_CANCEL, seen)
        self.assertNotIn(REPORT_GENERATOR, seen)
        self.assertEqual(
            graph.get_state(cfg).values["approval_status"], ApprovalStatus.REJECTED
        )

    def test_fastapi_exposes_compiled_graph(self) -> None:
        with TestClient(app) as client:
            self.assertEqual(client.get("/health").json()["status"], "ok")
            self.assertIsNotNone(client.app.state.graph)
            self.assertIn(HITL_GATE, client.app.state.graph.get_graph().nodes)


if __name__ == "__main__":
    unittest.main()
