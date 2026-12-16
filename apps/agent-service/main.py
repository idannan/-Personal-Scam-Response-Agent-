"""PULIH Agent Service - FastAPI entrypoint.

TASK-101 exposed /health. TASK-201 wired the compiled LangGraph DAG into
app state. TASK-203 selects a PostgreSQL checkpointer (with an observable
in-memory fallback) and reports the active mode through /health.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from graph import CheckpointerInfo, build_graph, create_checkpointer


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
    version="0.3.0",
    lifespan=lifespan,
)


@app.get("/health")
def health() -> dict:
    info = getattr(
        app.state,
        "checkpointer_info",
        CheckpointerInfo(mode="memory", persistent=False, error="not initialized"),
    )
    return {
        "status": "ok",
        "service": "agent-service",
        "checkpointer": info.as_dict(),
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
