"""PULIH Agent Service - FastAPI entrypoint.

TASK-101 scaffold exposed only /health. TASK-201 wires the compiled
LangGraph DAG into FastAPI application state so later tasks (SSE stream,
HITL resume, investigation API) can reuse one graph instance.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from graph import build_graph


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.graph = build_graph()
    try:
        yield
    finally:
        app.state.graph = None


app = FastAPI(
    title="PULIH Agent Service",
    version="0.2.0",
    lifespan=lifespan,
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "agent-service"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
