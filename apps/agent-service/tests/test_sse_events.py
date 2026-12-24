"""TASK-303: SSE broker, frame formatting, and node-progress emitter (offline)."""

import asyncio
import json
import unittest
from types import SimpleNamespace

from graph import HITL_GATE, SSEBroker, build_graph, run_graph_with_events
from graph.events import (
    NODE_EVENT_NAMES,
    publish_redis_event,
    redis_event_envelope,
)
from models.state import AgentSharedState

REPORT_ID = "report-303"


class FakeRedis:
    def __init__(self) -> None:
        self.published: list[tuple[str, str]] = []

    def publish(self, channel: str, message: str) -> None:
        self.published.append((channel, message))


class FallbackGraph:
    """Graph without ``stream`` to verify the ``invoke`` fallback."""

    def __init__(self, next_nodes=()) -> None:
        self.next_nodes = next_nodes
        self.invoked = False

    def invoke(self, state, config) -> None:
        self.invoked = True

    def get_state(self, config):
        return SimpleNamespace(
            next=self.next_nodes,
            values={
                "proposed_actions": [{"action_type": "GENERATE_REPORT_AND_BLACKLIST"}],
                "verification_results": [
                    {"entity": "1234567890", "is_blacklisted": True}
                ],
            },
        )


class SSEBrokerTest(unittest.TestCase):
    def test_frame_format(self) -> None:
        event = SSEBroker().publish(REPORT_ID, "agent_status", {"node": "Orchestrator", "status": "running"})

        self.assertEqual(event.id, 1)
        self.assertEqual(
            event.format(),
            'id: 1\nevent: agent_status\ndata: {"node": "Orchestrator", "status": "running"}\n\n',
        )

    def test_history_replay_by_last_event_id(self) -> None:
        broker = SSEBroker()
        first = broker.publish(REPORT_ID, "agent_status", {"status": "running"})
        second = broker.publish(REPORT_ID, "hitl_approval_required", {"report_id": REPORT_ID})
        broker.publish("other-report", "agent_status", {"status": "completed"})

        history = broker.history_since(REPORT_ID, first.id)
        self.assertEqual([item.id for item in history], [second.id])
        self.assertEqual(history[0].event, "hitl_approval_required")
        self.assertTrue(broker.has_report(REPORT_ID))

    def test_publish_callback_uses_payload_report_id(self) -> None:
        broker = SSEBroker()
        emit = broker.publish_callback("fallback-report")
        emit("agent_status", {"report_id": REPORT_ID, "status": "running"})

        self.assertTrue(broker.has_report(REPORT_ID))
        self.assertFalse(broker.has_report("fallback-report"))

    def test_stream_replays_then_stops_on_terminal_event(self) -> None:
        async def scenario() -> list[str]:
            broker = SSEBroker(heartbeat_seconds=0.02)
            broker.publish(REPORT_ID, "agent_status", {"status": "running"})
            frames: list[str] = []

            async def collect() -> None:
                async for frame in broker.stream(REPORT_ID, 0):
                    frames.append(frame)

            task = asyncio.create_task(collect())
            await asyncio.sleep(0)
            broker.publish(REPORT_ID, "agent_status", {"status": "completed"})
            broker.publish(REPORT_ID, "agent_status", {"node": "Pipeline", "status": "completed"})
            await task
            self.assertEqual(broker.subscriber_count(REPORT_ID), 0)
            return frames

        frames = asyncio.run(scenario())
        self.assertEqual(len(frames), 3)
        self.assertIn("event: agent_status", frames[0])
        self.assertIn('"status": "running"', frames[0])
        self.assertIn('"node": "Pipeline"', frames[2])

    def test_stream_emits_heartbeat_when_idle(self) -> None:
        async def scenario() -> str:
            broker = SSEBroker(heartbeat_seconds=0.01)
            stream = broker.stream(REPORT_ID, 0)
            frame = await asyncio.wait_for(stream.__anext__(), timeout=1)
            await stream.aclose()
            return frame

        self.assertEqual(asyncio.run(scenario()), ": keepalive\n\n")

    def test_redis_envelope_and_publish(self) -> None:
        fake = FakeRedis()
        payload = {"report_id": REPORT_ID, "status": "running"}
        publish_redis_event(fake, "agent_status", payload, channel="pulih:test")

        self.assertEqual(fake.published[0][0], "pulih:test")
        self.assertEqual(
            json.loads(fake.published[0][1]),
            {"event": "agent_status", "data": payload},
        )
        self.assertEqual(redis_event_envelope("agent_status", payload), fake.published[0][1])


class RunGraphWithEventsTest(unittest.TestCase):
    def test_streaming_graph_emits_node_progress_and_hitl(self) -> None:
        graph = build_graph()
        config = {"configurable": {"thread_id": REPORT_ID}}
        events: list[tuple[str, dict]] = []
        state = AgentSharedState(
            report_id=REPORT_ID, user_id="usr-303", thread_id=REPORT_ID
        )

        snapshot, next_nodes = run_graph_with_events(
            graph, state, config, REPORT_ID, lambda n, p: events.append((n, p))
        )

        self.assertEqual(next_nodes, (HITL_GATE,))
        self.assertIsNotNone(snapshot)
        names = [event for event, _ in events]
        self.assertEqual(names[-1], "hitl_approval_required")
        self.assertEqual(events[0][1]["node"], "Orchestrator")
        self.assertEqual(events[0][1]["status"], "running")
        completed = [p["node"] for n, p in events if n == "agent_status" and p["status"] == "completed"]
        self.assertIn("Verification_Agent", completed)
        self.assertIn("Response_Mitigation_Agent", completed)
        self.assertNotIn("Evidence_OCR_Agent", completed)
        approval = events[-1][1]
        self.assertEqual(approval["approval_id"], f"app-{REPORT_ID}")
        self.assertEqual(approval["report_id"], REPORT_ID)

    def test_verification_event_carries_threat_found(self) -> None:
        graph = build_graph()
        config = {"configurable": {"thread_id": REPORT_ID}}
        events: list[tuple[str, dict]] = []
        state = AgentSharedState(
            report_id=REPORT_ID,
            user_id="usr-303",
            thread_id=REPORT_ID,
            verification_results=[
                {
                    "source": "blacklist_db",
                    "entity": "1234567890",
                    "is_blacklisted": True,
                    "threat_score": 1.0,
                    "details": {"category": "Fake Transfer", "report_count": 5},
                }
            ],
        )

        run_graph_with_events(
            graph, state, config, REPORT_ID, lambda n, p: events.append((n, p))
        )

        verification = [
            p
            for n, p in events
            if n == "agent_status" and p.get("node") == "Verification_Agent"
        ]
        self.assertEqual(len(verification), 1)
        self.assertTrue(verification[0]["threat_found"])

    def test_fallback_graph_keeps_invoke_contract(self) -> None:
        graph = FallbackGraph(next_nodes=(HITL_GATE,))
        events: list[tuple[str, dict]] = []

        _snapshot, next_nodes = run_graph_with_events(
            graph, None, {}, REPORT_ID, lambda n, p: events.append((n, p))
        )

        self.assertTrue(graph.invoked)
        self.assertEqual(next_nodes, (HITL_GATE,))
        self.assertEqual([n for n, _ in events], ["agent_status", "hitl_approval_required"])
        self.assertEqual(events[1][1]["proposed_action"], "GENERATE_REPORT_AND_BLACKLIST")

    def test_fallback_completed_graph_emits_pipeline_completed(self) -> None:
        graph = FallbackGraph(next_nodes=())
        events: list[tuple[str, dict]] = []

        run_graph_with_events(
            graph, None, {}, REPORT_ID, lambda n, p: events.append((n, p))
        )

        self.assertEqual(events[-1][1]["node"], "Pipeline")
        self.assertEqual(events[-1][1]["status"], "completed")

    def test_node_name_map_covers_all_dag_nodes(self) -> None:
        from graph import NODE_NAMES

        for node in NODE_NAMES:
            self.assertIn(node, NODE_EVENT_NAMES)


if __name__ == "__main__":
    unittest.main()
