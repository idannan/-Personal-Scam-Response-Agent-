"""TASK-302: Redis queue worker consumer tests (offline fake Redis)."""

import json
import unittest
from types import SimpleNamespace

from graph import HITL_GATE
from worker import DEFAULT_DLQ_NAME, DEFAULT_QUEUE_NAME, InvestigationWorker


class FakeRedisQueue:
    """Minimal in-memory Redis list stub supporting rpush/blpop."""

    def __init__(self) -> None:
        self.lists: dict[str, list[str]] = {}

    def rpush(self, key: str, value: str) -> int:
        bucket = self.lists.setdefault(key, [])
        bucket.append(value)
        return len(bucket)

    def blpop(self, key: str, timeout: int = 1):
        bucket = self.lists.get(key) or []
        if not bucket:
            return None
        return (key, bucket.pop(0))


class FakeGraph:
    def __init__(self, next_nodes=(HITL_GATE,), error: Exception | None = None) -> None:
        self.next_nodes = next_nodes
        self.error = error
        self.calls: list[tuple] = []

    def invoke(self, state, config) -> None:
        self.calls.append((state, config))
        if self.error is not None:
            raise self.error

    def get_state(self, config):
        return SimpleNamespace(
            next=self.next_nodes,
            values={"proposed_actions": [{"action_type": "GENERATE_REPORT"}]},
        )


def sample_job(**overrides) -> dict:
    payload = {
        "job_type": "incident_investigation",
        "job_id": "job-302-1",
        "report_id": "rpt-302-1",
        "thread_id": "rpt-302-1",
        "investigation_id": "inv-302-1",
        "user_id": "usr-302-1",
        "ticket_number": "PLH-2026-00001",
        "version": "v1.0",
        "category": "fake_transfer",
        "title": "Dugaan Transfer Palsu",
        "description": "Struk transfer mencurigakan",
        "evidence_list": [
            {
                "file_path": "evidences/rpt-302-1/struk.png",
                "sha256": "a" * 64,
                "mime_type": "image/png",
            }
        ],
        "attempt": 1,
        "max_attempts": 3,
    }
    payload.update(overrides)
    return payload


class InvestigationWorkerTest(unittest.TestCase):
    def test_run_once_returns_none_when_queue_empty(self) -> None:
        redis = FakeRedisQueue()
        worker = InvestigationWorker(redis_client=redis, graph=FakeGraph())
        self.assertIsNone(worker.run_once(timeout=1))

    def test_consumes_valid_job_pauses_at_hitl_and_emits_events(self) -> None:
        redis = FakeRedisQueue()
        graph = FakeGraph(next_nodes=(HITL_GATE,))
        events: list[tuple[str, dict]] = []
        worker = InvestigationWorker(
            redis_client=redis,
            graph=graph,
            on_event=lambda name, data: events.append((name, data)),
        )

        redis.rpush(DEFAULT_QUEUE_NAME, json.dumps(sample_job()))
        result = worker.run_once(timeout=1)

        self.assertIsNotNone(result)
        self.assertEqual(result.status, "awaiting_approval")
        self.assertEqual(result.job_id, "job-302-1")
        self.assertEqual(result.thread_id, "rpt-302-1")
        self.assertEqual(len(graph.calls), 1)

        state, config = graph.calls[0]
        self.assertEqual(config["configurable"]["thread_id"], "rpt-302-1")
        self.assertEqual(state.report_id, "rpt-302-1")
        self.assertEqual(len(state.evidence_list), 1)

        event_names = [name for name, _ in events]
        self.assertEqual(event_names, ["agent_status", "hitl_approval_required"])
        self.assertEqual(events[1][1]["approval_id"], "app-rpt-302-1")

    def test_malformed_or_wrong_job_type_is_dead_lettered(self) -> None:
        redis = FakeRedisQueue()
        graph = FakeGraph()
        worker = InvestigationWorker(redis_client=redis, graph=graph)

        redis.rpush(DEFAULT_QUEUE_NAME, "{not-valid-json")
        res1 = worker.run_once(timeout=1)
        self.assertEqual(res1.status, "dead_lettered")

        redis.rpush(DEFAULT_QUEUE_NAME, json.dumps(sample_job(job_type="other_job")))
        res2 = worker.run_once(timeout=1)
        self.assertEqual(res2.status, "dead_lettered")

        self.assertEqual(len(graph.calls), 0)
        self.assertEqual(len(redis.lists[DEFAULT_DLQ_NAME]), 2)

    def test_retries_until_max_attempts_then_dead_letters(self) -> None:
        redis = FakeRedisQueue()
        graph = FakeGraph(error=RuntimeError("gemini timeout"))
        events: list[tuple[str, dict]] = []
        worker = InvestigationWorker(
            redis_client=redis,
            graph=graph,
            retry_base_delay=0.0,
            on_event=lambda name, data: events.append((name, data)),
        )

        redis.rpush(DEFAULT_QUEUE_NAME, json.dumps(sample_job(attempt=1, max_attempts=2)))

        first = worker.run_once(timeout=1)
        self.assertEqual(first.status, "retried")
        requeued = json.loads(redis.lists[DEFAULT_QUEUE_NAME][0])
        self.assertEqual(requeued["attempt"], 2)
        self.assertIn("gemini timeout", requeued["last_error"])

        second = worker.run_once(timeout=1)
        self.assertEqual(second.status, "dead_lettered")
        self.assertEqual(len(redis.lists.get(DEFAULT_QUEUE_NAME, [])), 0)
        self.assertEqual(len(redis.lists[DEFAULT_DLQ_NAME]), 1)
        self.assertEqual(events[-1][1]["status"], "failed")


if __name__ == "__main__":
    unittest.main()
