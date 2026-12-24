"""Real-time SSE event bus and node-progress emitter (TASK-303).

Contract: SDD:273-288 and OpenAPI:338-412. Emits ``agent_status`` per node and
``hitl_approval_required`` on the LangGraph interrupt, with monotonic event IDs
for ``Last-Event-ID`` replay. The in-process ``SSEBroker`` keeps tests and
single-process dev offline; an optional Redis Pub/Sub bridge (``PULIH_SSE_REDIS``)
connects a standalone ``worker.py`` process to the FastAPI stream.
"""

from __future__ import annotations

import asyncio
import json
import os
import threading
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Any, AsyncIterator, Callable

from .dag import HITL_GATE

EventCallback = Callable[[str, dict[str, Any]], None]

# Internal LangGraph node id -> human-readable agent name in SDD:282-285.
NODE_EVENT_NAMES = {
    "orchestrator": "Orchestrator",
    "evidence_ocr": "Evidence_OCR_Agent",
    "verification": "Verification_Agent",
    "classification_risk": "Classification_Risk_Agent",
    "conflict_resolver": "Conflict_Resolver_Agent",
    "response_mitigation": "Response_Mitigation_Agent",
    "hitl_gate": "HITL_Gate",
    "report_generator": "Report_Generator_Agent",
    "audit_log_cancel": "Audit_Log_Cancel",
}

DEFAULT_HISTORY_LIMIT = 200
DEFAULT_HEARTBEAT_SECONDS = 15.0
DEFAULT_REDIS_SSE_CHANNEL = "pulih:sse:events"


def sse_redis_enabled() -> bool:
    return os.getenv("PULIH_SSE_REDIS", "").strip().lower() in {"1", "true", "yes"}


def redis_sse_channel() -> str:
    return os.getenv("REDIS_SSE_CHANNEL", DEFAULT_REDIS_SSE_CHANNEL).strip()


@dataclass(frozen=True)
class SSEEvent:
    id: int
    event: str
    data: dict[str, Any]

    def format(self) -> str:
        payload = json.dumps(self.data, ensure_ascii=False, default=str)
        return f"id: {self.id}\nevent: {self.event}\ndata: {payload}\n\n"


def _is_terminal(item: SSEEvent) -> bool:
    return (
        item.event == "agent_status"
        and item.data.get("node") == "Pipeline"
        and item.data.get("status") in ("completed", "failed")
    )


class SSEBroker:
    """Thread-safe per-report event bus with bounded replay history.

    ``publish`` may be called from a worker thread, an async route, or a Redis
    listener; subscribers are async generators consumed by ``StreamingResponse``.
    """

    def __init__(
        self,
        history_limit: int = DEFAULT_HISTORY_LIMIT,
        heartbeat_seconds: float = DEFAULT_HEARTBEAT_SECONDS,
    ) -> None:
        self._lock = threading.Lock()
        self._counter = 0
        self._history_limit = history_limit
        self.heartbeat_seconds = heartbeat_seconds
        self._history: dict[str, deque[SSEEvent]] = defaultdict(
            lambda: deque(maxlen=history_limit)
        )
        self._subscribers: dict[
            str, list[tuple[asyncio.AbstractEventLoop, asyncio.Queue[SSEEvent]]]
        ] = defaultdict(list)

    def publish(self, report_id: str, event: str, data: dict[str, Any]) -> SSEEvent:
        report_id = str(report_id or "")
        if not report_id:
            raise ValueError("SSE publish requires a report_id")
        with self._lock:
            self._counter += 1
            item = SSEEvent(id=self._counter, event=event, data=dict(data))
            self._history[report_id].append(item)
            subscribers = list(self._subscribers.get(report_id, ()))
        for loop, queue in subscribers:
            try:
                if loop.is_running():
                    loop.call_soon_threadsafe(queue.put_nowait, item)
                else:
                    queue.put_nowait(item)
            except RuntimeError:  # loop already closed
                continue
        return item

    def publish_callback(self, report_id: str | None = None) -> EventCallback:
        """Adapter for the synchronous ``InvestigationWorker.on_event`` hook."""

        def _callback(event_name: str, payload: dict[str, Any]) -> None:
            data = dict(payload or {})
            target = str(data.get("report_id") or report_id or "")
            if target:
                self.publish(target, event_name, data)

        return _callback

    def history_since(self, report_id: str, last_event_id: int = 0) -> list[SSEEvent]:
        with self._lock:
            return [
                item
                for item in self._history.get(report_id, ())
                if item.id > last_event_id
            ]

    def has_report(self, report_id: str) -> bool:
        with self._lock:
            return bool(self._history.get(report_id))

    def subscriber_count(self, report_id: str) -> int:
        with self._lock:
            return len(self._subscribers.get(report_id, ()))

    def _register(
        self, report_id: str
    ) -> tuple[asyncio.AbstractEventLoop, asyncio.Queue[SSEEvent]]:
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[SSEEvent] = asyncio.Queue()
        with self._lock:
            self._subscribers[report_id].append((loop, queue))
        return loop, queue

    def _unregister(
        self,
        report_id: str,
        entry: tuple[asyncio.AbstractEventLoop, asyncio.Queue[SSEEvent]],
    ) -> None:
        with self._lock:
            items = self._subscribers.get(report_id, [])
            if entry in items:
                items.remove(entry)
            if not items:
                self._subscribers.pop(report_id, None)

    async def stream(
        self, report_id: str, last_event_id: int = 0
    ) -> AsyncIterator[str]:
        """Yield replayed frames, then live frames and keepalive comments."""
        entry = self._register(report_id)
        queue = entry[1]
        last_sent = last_event_id
        try:
            for item in self.history_since(report_id, last_event_id):
                yield item.format()
                last_sent = item.id
                if _is_terminal(item):
                    return

            # Client resumed from the terminal event itself; nothing left to wait for.
            if last_event_id:
                history = self.history_since(report_id, 0)
                if history and history[-1].id <= last_event_id and _is_terminal(history[-1]):
                    return

            while True:
                try:
                    item = await asyncio.wait_for(
                        queue.get(), timeout=self.heartbeat_seconds
                    )
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                if item.id <= last_sent:
                    continue
                yield item.format()
                last_sent = item.id
                if _is_terminal(item):
                    break
        finally:
            self._unregister(report_id, entry)


def redis_event_envelope(event_name: str, payload: dict[str, Any]) -> str:
    return json.dumps(
        {"event": event_name, "data": payload}, ensure_ascii=False, default=str
    )


def publish_redis_event(
    redis_client: Any,
    event_name: str,
    payload: dict[str, Any],
    channel: str | None = None,
) -> None:
    """Publish one event to the shared Redis channel for standalone workers."""
    redis_client.publish(
        channel or redis_sse_channel(), redis_event_envelope(event_name, payload)
    )


async def consume_redis_events(
    broker: SSEBroker, redis_url: str, channel: str | None = None
) -> None:
    """Forward Redis Pub/Sub events into the local broker until cancelled."""
    import redis.asyncio as aioredis

    async with aioredis.from_url(redis_url) as client:
        pubsub = client.pubsub()
        await pubsub.subscribe(channel or redis_sse_channel())
        try:
            async for message in pubsub.listen():
                if message.get("type") != "message":
                    continue
                raw = message.get("data")
                if isinstance(raw, bytes):
                    raw = raw.decode("utf-8")
                try:
                    envelope = json.loads(raw)
                except (TypeError, ValueError):
                    continue
                if not isinstance(envelope, dict):
                    continue
                data = envelope.get("data")
                if not isinstance(data, dict):
                    continue
                report_id = str(data.get("report_id") or "")
                if report_id:
                    broker.publish(report_id, str(envelope.get("event") or ""), data)
        finally:
            await pubsub.aclose()


def _threat_found(graph: Any, config: dict[str, Any]) -> bool:
    try:
        snapshot = graph.get_state(config)
        values = getattr(snapshot, "values", {}) or {}
        for item in values.get("verification_results") or []:
            flag = (
                item.get("is_blacklisted")
                if isinstance(item, dict)
                else getattr(item, "is_blacklisted", False)
            )
            if flag:
                return True
    except Exception:  # noqa: BLE001 - never fail the pipeline for telemetry
        pass
    return False


def run_graph_with_events(
    graph: Any,
    state: Any,
    config: dict[str, Any],
    report_id: str,
    emit: EventCallback,
    investigation_id: str = "",
    attempt: int = 1,
) -> tuple[Any, tuple[str, ...]]:
    """Run the graph and emit node-level SSE events (fallback: ``invoke``).

    ``stream_mode="updates"`` yields after each node completes, so we emit an
    honest ``running`` event for the pipeline start and ``completed`` per node,
    without claiming a node is running before it actually starts.
    """
    base = {
        "report_id": report_id,
        "investigation_id": investigation_id,
        "attempt": attempt,
    }

    def status_event(node: str, status: str, **extra: Any) -> None:
        emit("agent_status", {"node": node, "status": status, **base, **extra})

    status_event("Orchestrator", "running", message="Memulai investigasi laporan...")

    if hasattr(graph, "stream"):
        for chunk in graph.stream(state, config, stream_mode="updates"):
            if not isinstance(chunk, dict):
                continue
            for node, _update in chunk.items():
                if node == "__interrupt__":
                    continue
                extra: dict[str, Any] = {}
                if node == "verification":
                    extra["threat_found"] = _threat_found(graph, config)
                status_event(NODE_EVENT_NAMES.get(node, node), "completed", **extra)
    else:
        graph.invoke(state, config)

    snapshot = graph.get_state(config)
    next_nodes = tuple(getattr(snapshot, "next", ()) or ())
    if next_nodes == (HITL_GATE,):
        values = getattr(snapshot, "values", {}) or {}
        proposed = values.get("proposed_actions") or []
        first = proposed[0] if proposed else {}
        action_type = (
            first.get("action_type")
            if isinstance(first, dict)
            else getattr(first, "action_type", "GENERATE_REPORT")
        )
        from .hitl import approval_id

        emit(
            "hitl_approval_required",
            {
                "report_id": report_id,
                "approval_id": approval_id(report_id),
                "proposed_action": action_type or "GENERATE_REPORT",
                "investigation_id": investigation_id,
            },
        )
    elif not next_nodes:
        status_event("Pipeline", "completed")

    return snapshot, next_nodes
