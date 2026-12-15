"""PULIH Agent Service - FastAPI entrypoint (TASK-101 scaffold).

LangGraph orchestration, tool calling, and Gemini integration are
implemented in later tasks (TASK-201+); this scaffold only exposes a
health endpoint so the service can be run and verified in isolation.
"""

from fastapi import FastAPI

app = FastAPI(title="PULIH Agent Service", version="0.1.0")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "agent-service"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
