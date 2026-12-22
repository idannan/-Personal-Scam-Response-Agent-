"""PULIH Agent Service - FastAPI entrypoint.

TASK-101 exposed /health. TASK-201 wired the compiled LangGraph DAG into
app state. TASK-203 selects a PostgreSQL checkpointer (with an observable
in-memory fallback) and reports the active mode through /health. TASK-208
adds the HITL approval decision endpoint (SDD:290-310).
"""

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict

from graph import HITL_GATE, CheckpointerInfo, build_graph, create_checkpointer
from graph.hitl import approval_id, apply_decision
from models.state import AgentSharedState
from worker import queue_config


@asynccontextmanager
async def lifespan(app: FastAPI):
    with create_checkpointer() as (saver, info):
        app.state.graph = build_graph(checkpointer=saver)
        app.state.checkpointer = saver
        app.state.checkpointer_info = info
        try:
            yield
        finally:
            app.state.graph = None
            app.state.checkpointer = None


app = FastAPI(
    title="PULIH Agent Service",
    version="0.4.0",
    lifespan=lifespan,
)


class ApprovalRequest(BaseModel):
    """SDD:296-302; `user_feedback` may carry MODIFIED parameters as JSON."""

    model_config = ConfigDict(extra="forbid")

    approval_id: str
    decision: str
    user_feedback: str | None = None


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


@app.post("/api/v1/investigations/{report_id}/approve")
def approve_action(report_id: str, request: ApprovalRequest) -> dict[str, Any]:
    """Record a HITL decision and resume the paused investigation.

    The agent service keys LangGraph threads by ``report_id`` (SDD:202); the
    approvals-table write remains a persistence seam for TASK-302.
    """
    graph = getattr(app.state, "graph", None)
    if graph is None:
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
    graph.invoke(None, config)
    return {
        "status": "success",
        "message": "Decision recorded. Resuming agent execution pipeline.",
        "investigation_status": "processing",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
