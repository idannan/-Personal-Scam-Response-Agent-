"""TASK-303: GET /api/v1/investigations/{report_id}/stream (offline)."""

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from graph import build_graph, run_graph_with_events
from graph.hitl import approval_id
from main import app
from models.state import AgentSharedState


def parse_frames(body: str) -> list[dict]:
    frames: list[dict] = []
    for block in body.strip().split("\n\n"):
        if not block.strip() or block.startswith(":"):
            continue
        frame = {}
        for line in block.splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            frame[key.strip()] = value.strip()
        frames.append(frame)
    return frames


class SSEEndpointTest(unittest.TestCase):
    def setUp(self) -> None:
        self.env = patch.dict(
            os.environ, {"PULIH_SSE_REDIS": "", "PULIH_EMBED_WORKER": ""}
        )
        self.env.start()
        self.addCleanup(self.env.stop)

        self.client = TestClient(app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.graph = build_graph()
        self.client.app.state.graph = self.graph
        self.broker = self.client.app.state.broker

    def stream(self, report_id: str, **headers):
        base = {"Accept": "text/event-stream"}
        base.update(headers)
        return self.client.get(
            f"/api/v1/investigations/{report_id}/stream", headers=base
        )

    def seed_paused(self, report_id: str) -> None:
        config = {"configurable": {"thread_id": report_id}}
        run_graph_with_events(
            self.graph,
            AgentSharedState(
                report_id=report_id, user_id="usr-303", thread_id=report_id
            ),
            config,
            report_id,
            self.broker.publish_callback(),
        )

    def test_stream_replays_agent_status_and_hitl_approval(self) -> None:
        report_id = "report-sse-1"
        self.seed_paused(report_id)
        self.broker.publish(
            report_id,
            "agent_status",
            {"node": "Pipeline", "status": "completed", "report_id": report_id},
        )

        response = self.stream(report_id)

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["content-type"], "text/event-stream; charset=utf-8")
        self.assertEqual(response.headers["cache-control"], "no-cache")
        self.assertEqual(response.headers["x-accel-buffering"], "no")
        frames = parse_frames(response.text)
        self.assertGreaterEqual(len(frames), 4)
        self.assertEqual(frames[0]["event"], "agent_status")
        self.assertEqual(frames[0]["id"], "1")
        approval = [f for f in frames if f["event"] == "hitl_approval_required"]
        self.assertEqual(len(approval), 1)
        self.assertIn(approval_id(report_id), approval[0]["data"])
        self.assertIn("GENERATE_REPORT", approval[0]["data"])
        self.assertEqual(frames[-1]["event"], "agent_status")
        self.assertIn('"node": "Pipeline"', frames[-1]["data"])

    def test_last_event_id_replays_only_newer_frames(self) -> None:
        report_id = "report-sse-replay"
        self.seed_paused(report_id)
        history = self.broker.history_since(report_id, 0)
        self.broker.publish(
            report_id,
            "agent_status",
            {"node": "Pipeline", "status": "completed", "report_id": report_id},
        )

        response = self.stream(report_id, **{"Last-Event-ID": str(history[1].id)})
        self.assertEqual(response.status_code, 200, response.text)
        frames = parse_frames(response.text)
        self.assertTrue(frames)
        self.assertTrue(all(int(frame["id"]) > history[1].id for frame in frames))
        self.assertEqual(frames[-1]["event"], "agent_status")

    def test_invalid_last_event_id_defaults_to_zero(self) -> None:
        report_id = "report-sse-badid"
        self.seed_paused(report_id)
        self.broker.publish(
            report_id,
            "agent_status",
            {"node": "Pipeline", "status": "completed", "report_id": report_id},
        )

        response = self.stream(report_id, **{"Last-Event-ID": "not-a-number"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(parse_frames(response.text)[0]["id"], "1")

    def test_accept_header_is_required(self) -> None:
        report_id = "report-sse-accept"
        self.seed_paused(report_id)

        response = self.client.get(f"/api/v1/investigations/{report_id}/stream")
        self.assertEqual(response.status_code, 406)
        self.assertIn("text/event-stream", response.json()["detail"])

    def test_unknown_report_is_not_found(self) -> None:
        response = self.stream("report-sse-missing")
        self.assertEqual(response.status_code, 404)

    def test_approve_publishes_resume_events_to_broker(self) -> None:
        report_id = "report-sse-approve"
        self.seed_paused(report_id)

        approved = self.client.post(
            f"/api/v1/investigations/{report_id}/approve",
            json={"approval_id": approval_id(report_id), "decision": "APPROVED"},
        )
        self.assertEqual(approved.status_code, 200, approved.text)

        response = self.stream(report_id)
        self.assertEqual(response.status_code, 200, response.text)
        frames = parse_frames(response.text)
        nodes = [f["data"] for f in frames if f["event"] == "agent_status"]
        self.assertTrue(any("Report_Generator_Agent" in data for data in nodes))
        self.assertTrue(any('"node": "Pipeline"' in data for data in nodes))


if __name__ == "__main__":
    unittest.main()
