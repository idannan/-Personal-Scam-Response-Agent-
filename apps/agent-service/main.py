"""PULIH Agent Service - FastAPI entrypoint.

TASK-101 exposed /health. TASK-201 wired the compiled LangGraph DAG into
app state. TASK-203 selects a PostgreSQL checkpointer (with an observable
in-memory fallback) and reports the active mode through /health. TASK-208
adds the HITL approval decision endpoint (SDD:290-310). TASK-303 streams
node-level progress over Server-Sent Events (SDD:273-288, OpenAPI:338-412).
"""

from __future__ import annotations

import asyncio
import os
import threading
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict

from graph import HITL_GATE, CheckpointerInfo, build_graph, create_checkpointer
from graph.events import (
    SSEBroker,
    consume_redis_events,
    publish_redis_event,
    run_graph_with_events,
    sse_redis_enabled,
)
from graph.hitl import approval_id, apply_decision
from models.state import AgentSharedState
from worker import InvestigationWorker, create_redis_client, queue_config


def _event_sink(broker: SSEBroker) -> Any:
    """Return the active event callback; Redis mode forwards via the listener."""
    if sse_redis_enabled():
        client = create_redis_client()
        return lambda name, payload: publish_redis_event(client, name, payload)
    return broker.publish_callback()


@asynccontextmanager
async def lifespan(app: FastAPI):
    broker = SSEBroker()
    app.state.broker = broker
    app.state.redis_listener = None
    app.state.worker_thread = None
    app.state.worker = None

    redis_task: asyncio.Task | None = None
    if sse_redis_enabled():
        redis_task = asyncio.create_task(
            consume_redis_events(broker, queue_config()["redis_url"])
        )
        app.state.redis_listener = redis_task

    embedded = os.getenv("PULIH_EMBED_WORKER", "").strip().lower()
    if embedded in {"1", "true", "yes"}:
        worker = InvestigationWorker(
            redis_client=create_redis_client(),
            graph=build_graph(),
            on_event=_event_sink(broker),
        )
        thread = threading.Thread(
            target=worker.run_forever, name="pulih-worker", daemon=True
        )
        app.state.worker = worker
        app.state.worker_thread = thread
        thread.start()

    with create_checkpointer() as (saver, info):
        app.state.graph = build_graph(checkpointer=saver)
        app.state.checkpointer = saver
        app.state.checkpointer_info = info
        try:
            yield
        finally:
            worker = getattr(app.state, "worker", None)
            if worker is not None:
                worker.stop()
                thread = getattr(app.state, "worker_thread", None)
                if thread is not None:
                    thread.join(timeout=3)
            if redis_task is not None:
                redis_task.cancel()
                try:
                    await redis_task
                except asyncio.CancelledError:
                    pass
            app.state.graph = None
            app.state.checkpointer = None
            app.state.broker = None
            app.state.worker = None
            app.state.worker_thread = None
            app.state.redis_listener = None


app = FastAPI(
    title="PULIH Agent Service",
    version="0.5.0",
    lifespan=lifespan,
)


class ApprovalRequest(BaseModel):
    """SDD:296-302; `user_feedback` may carry MODIFIED parameters as JSON."""

    model_config = ConfigDict(extra="forbid")

    approval_id: str
    decision: str
    user_feedback: str | None = None


def _report_exists(graph: Any, broker: SSEBroker, report_id: str) -> bool:
    if broker.has_report(report_id):
        return True
    try:
        snapshot = graph.get_state({"configurable": {"thread_id": report_id}})
        values = getattr(snapshot, "values", {}) or {}
        return values.get("report_id") == report_id
    except Exception:  # unknown/unsupported thread key
        return False


@app.get("/health")
def health() -> dict:
    info = getattr(
        app.state,
        "checkpointer_info",
        CheckpointerInfo(mode="memory", persistent=False, error="not initialized"),
    )
    qcfg = queue_config()
    return {
        "status": "ok",
        "service": "agent-service",
        "checkpointer": info.as_dict(),
        "queue": {
            "name": qcfg["queue_name"],
            "dead_letter_queue": qcfg["dead_letter_queue"],
        },
    }


@app.get("/api/v1/investigations/{report_id}/stream")
async def stream_investigation(report_id: str, request: Request) -> StreamingResponse:
    """Stream ``agent_status`` and ``hitl_approval_required`` SSE frames."""
    accept = (request.headers.get("accept") or "").lower()
    if "text/event-stream" not in accept:
        raise HTTPException(
            status_code=406, detail="Accept: text/event-stream is required"
        )
    graph = getattr(app.state, "graph", None)
    broker = getattr(app.state, "broker", None)
    if graph is None or broker is None:
        raise HTTPException(status_code=503, detail="agent service is not ready")
    if not _report_exists(graph, broker, report_id):
        raise HTTPException(status_code=404, detail="investigation not found")

    raw_last_id = request.headers.get("last-event-id", "0")
    try:
        last_event_id = max(0, int(raw_last_id))
    except ValueError:
        last_event_id = 0

    async def generator() -> AsyncIterator[str]:
        async for frame in broker.stream(report_id, last_event_id):
            if await request.is_disconnected():
                break
            yield frame

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/v1/investigations/{report_id}/approve")
def approve_action(report_id: str, request: ApprovalRequest) -> dict[str, Any]:
    """Record a HITL decision and resume the paused investigation.

    The agent service keys LangGraph threads by ``report_id`` (SDD:202); the
    approvals-table write remains a persistence seam for TASK-302.
    """
    graph = getattr(app.state, "graph", None)
    broker = getattr(app.state, "broker", None)
    if graph is None or broker is None:
        raise HTTPException(status_code=503, detail="agent graph is not ready")

    config = {"configurable": {"thread_id": report_id}}
    try:
        snapshot = graph.get_state(config)
    except Exception as exc:  # unknown/unsupported thread key
        raise HTTPException(status_code=404, detail="investigation not found") from exc

    values = snapshot.values or {}
    status = values.get("approval_status")
    status_value = getattr(status, "value", status)
    if not values or values.get("report_id") != report_id:
        raise HTTPException(status_code=404, detail="investigation not found")
    if tuple(snapshot.next) != (HITL_GATE,) or status_value != "PENDING":
        raise HTTPException(
            status_code=409,
            detail="approval already decided or investigation not awaiting approval",
        )
    if request.approval_id != approval_id(report_id):
        raise HTTPException(
            status_code=409, detail="approval_id does not match the pending approval"
        )

    state = AgentSharedState.model_validate(values)
    try:
        patch = apply_decision(state, request.decision, request.user_feedback)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    graph.update_state(config, patch)
    run_graph_with_events(
        graph, None, config, report_id, _event_sink(broker)
    )
    return {
        "status": "success",
        "message": "Decision recorded. Resuming agent execution pipeline.",
        "investigation_status": "processing",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
