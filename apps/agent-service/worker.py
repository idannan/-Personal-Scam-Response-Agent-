"""Redis queue worker consumer for PULIH Agent Service (TASK-302).

Consumes JSON ``incident_investigation`` jobs published by Laravel's
``RedisInvestigationQueueProducer`` (SRS §6.5) via ``BLPOP`` and invokes
the compiled LangGraph DAG (TASK-201..209) keyed by ``thread_id``.

Transient execution failures are retried with exponential backoff up to
``max_attempts``; exhausted or malformed payloads are routed to the
dead-letter queue without crashing the worker (SRS §6.6).
"""

from __future__ import annotations

import json
import logging
import os
import signal
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from graph import HITL_GATE, build_graph, create_checkpointer
from graph.hitl import approval_id
from models.state import AgentSharedState, EvidenceItem

logger = logging.getLogger(__name__)

DEFAULT_REDIS_URL = "redis://127.0.0.1:6379/0"
DEFAULT_QUEUE_NAME = "pulih:queue:investigations"
DEFAULT_DLQ_NAME = "pulih:queue:investigations:failed"
DEFAULT_JOB_TYPE = "incident_investigation"

EventCallback = Callable[[str, dict[str, Any]], None]


class InvestigationJob(BaseModel):
    """Shared JSON job contract produced by Laravel (TASK-302)."""

    model_config = ConfigDict(extra="ignore")

    job_type: str = DEFAULT_JOB_TYPE
    job_id: str
    report_id: str
    thread_id: str = ""
    investigation_id: str = ""
    user_id: str
    ticket_number: str = ""
    version: str = "v1.0"
    category: str = ""
    title: str = ""
    description: Optional[str] = None
    evidence_list: list[EvidenceItem] = Field(default_factory=list)
    attempt: int = Field(default=1, ge=1)
    max_attempts: int = Field(default=3, ge=1, le=10)
    enqueued_at: Optional[str] = None
    last_error: Optional[str] = None

    def effective_thread_id(self) -> str:
        return self.thread_id or self.report_id

    def to_shared_state(self) -> AgentSharedState:
        return AgentSharedState(
            report_id=self.report_id,
            user_id=self.user_id,
            thread_id=self.effective_thread_id(),
            version=self.version,
            evidence_list=self.evidence_list,
        )


@dataclass(frozen=True)
class WorkerResult:
    status: str
    job_id: Optional[str] = None
    report_id: Optional[str] = None
    thread_id: Optional[str] = None
    error: Optional[str] = None


def queue_config() -> dict[str, Any]:
    """Return Redis queue configuration from environment variables."""
    return {
        "redis_url": os.getenv("REDIS_URL", DEFAULT_REDIS_URL),
        "queue_name": os.getenv("REDIS_INVESTIGATION_QUEUE", DEFAULT_QUEUE_NAME),
        "dead_letter_queue": os.getenv("REDIS_DEAD_LETTER_QUEUE", DEFAULT_DLQ_NAME),
    }


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class InvestigationWorker:
    """Blocking Redis consumer executing LangGraph investigation jobs."""

    def __init__(
        self,
        redis_client: Any,
        graph: Any,
        queue_name: Optional[str] = None,
        dead_letter_queue: Optional[str] = None,
        retry_base_delay: float = 0.0,
        on_event: Optional[EventCallback] = None,
    ) -> None:
        cfg = queue_config()
        self.redis = redis_client
        self.graph = graph
        self.queue_name = queue_name or cfg["queue_name"]
        self.dead_letter_queue = dead_letter_queue or cfg["dead_letter_queue"]
        self.retry_base_delay = retry_base_delay
        self.on_event = on_event
        self._running = True

    def stop(self) -> None:
        """Signal the worker loop to exit cleanly after the current poll."""
        self._running = False

    def _emit(self, event_name: str, payload: dict[str, Any]) -> None:
        if self.on_event is None:
            return
        try:
            self.on_event(event_name, payload)
        except Exception:  # pragma: no cover - hook failures must not break jobs
            logger.exception("on_event callback failed for event=%s", event_name)

    def _dead_letter(self, raw_payload: Any, error: str, job_id: Optional[str] = None) -> None:
        if isinstance(raw_payload, bytes):
            raw_text = raw_payload.decode("utf-8", errors="replace")
        else:
            raw_text = str(raw_payload)

        envelope = {
            "job_id": job_id,
            "error": error,
            "failed_at": _now_iso(),
            "payload": raw_text,
        }
        self.redis.rpush(self.dead_letter_queue, json.dumps(envelope))

    def _parse_job(self, raw_payload: Any) -> InvestigationJob:
        if isinstance(raw_payload, bytes):
            raw_payload = raw_payload.decode("utf-8")
        if isinstance(raw_payload, str):
            data = json.loads(raw_payload)
        elif isinstance(raw_payload, dict):
            data = raw_payload
        else:
            raise ValueError(f"Unsupported job payload type: {type(raw_payload).__name__}")

        if not isinstance(data, dict):
            raise ValueError("Job payload must be a JSON object")
        if data.get("job_type") != DEFAULT_JOB_TYPE:
            raise ValueError(f"Unsupported job_type: {data.get('job_type')!r}")

        return InvestigationJob.model_validate(data)

    def process_raw(self, raw_payload: Any) -> WorkerResult:
        """Parse, validate, execute, and retry/dead-letter a single raw job."""
        try:
            job = self._parse_job(raw_payload)
        except (ValueError, ValidationError, json.JSONDecodeError) as exc:
            error = f"invalid_payload: {exc}"
            logger.warning("Dead-lettering invalid job payload: %s", error)
            self._dead_letter(raw_payload, error)
            return WorkerResult(status="dead_lettered", error=error)

        thread_id = job.effective_thread_id()
        config = {"configurable": {"thread_id": thread_id}}
        state = job.to_shared_state()

        self._emit(
            "agent_status",
            {
                "node": "Orchestrator",
                "status": "running",
                "report_id": job.report_id,
                "investigation_id": job.investigation_id,
                "attempt": job.attempt,
                "message": "Memulai investigasi laporan...",
            },
        )

        try:
            self.graph.invoke(state, config)
            snapshot = self.graph.get_state(config)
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
                self._emit(
                    "hitl_approval_required",
                    {
                        "report_id": job.report_id,
                        "approval_id": approval_id(job.report_id),
                        "proposed_action": action_type or "GENERATE_REPORT",
                    },
                )
                return WorkerResult(
                    status="awaiting_approval",
                    job_id=job.job_id,
                    report_id=job.report_id,
                    thread_id=thread_id,
                )

            self._emit(
                "agent_status",
                {
                    "node": "Pipeline",
                    "status": "completed",
                    "report_id": job.report_id,
                    "investigation_id": job.investigation_id,
                },
            )
            return WorkerResult(
                status="completed",
                job_id=job.job_id,
                report_id=job.report_id,
                thread_id=thread_id,
            )
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            logger.exception(
                "Investigation job failed (job_id=%s report_id=%s attempt=%d/%d)",
                job.job_id,
                job.report_id,
                job.attempt,
                job.max_attempts,
            )
            if job.attempt < job.max_attempts:
                if self.retry_base_delay > 0:
                    time.sleep(self.retry_base_delay * (2 ** (job.attempt - 1)))
                retried = job.model_copy(
                    update={"attempt": job.attempt + 1, "last_error": error}
                )
                self.redis.rpush(self.queue_name, retried.model_dump_json())
                return WorkerResult(
                    status="retried",
                    job_id=job.job_id,
                    report_id=job.report_id,
                    thread_id=thread_id,
                    error=error,
                )

            self._dead_letter(job.model_dump_json(), error, job_id=job.job_id)
            self._emit(
                "agent_status",
                {
                    "node": "Pipeline",
                    "status": "failed",
                    "report_id": job.report_id,
                    "investigation_id": job.investigation_id,
                    "message": error,
                },
            )
            return WorkerResult(
                status="dead_lettered",
                job_id=job.job_id,
                report_id=job.report_id,
                thread_id=thread_id,
                error=error,
            )

    def run_once(self, timeout: int = 1) -> Optional[WorkerResult]:
        """Block up to ``timeout`` seconds for one job and process it."""
        item = self.redis.blpop(self.queue_name, timeout=timeout)
        if not item:
            return None
        _, raw_payload = item
        return self.process_raw(raw_payload)

    def run_forever(self, poll_timeout: int = 2) -> None:
        """Continuously consume jobs until ``stop()`` is invoked."""
        logger.info(
            "Starting PULIH investigation worker (queue=%s dlq=%s)",
            self.queue_name,
            self.dead_letter_queue,
        )
        while self._running:
            self.run_once(timeout=poll_timeout)
        logger.info("PULIH investigation worker stopped cleanly.")


def create_redis_client(redis_url: Optional[str] = None) -> Any:
    """Create a Redis client lazily so tests and API boot stay offline-safe."""
    import redis

    url = redis_url or queue_config()["redis_url"]
    return redis.Redis.from_url(url, decode_responses=True)


def main() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    cfg = queue_config()
    redis_client = create_redis_client(cfg["redis_url"])

    with create_checkpointer() as (saver, info):
        logger.info("Checkpointer initialized: %s", info.as_dict())
        graph = build_graph(checkpointer=saver)
        worker = InvestigationWorker(
            redis_client=redis_client,
            graph=graph,
            queue_name=cfg["queue_name"],
            dead_letter_queue=cfg["dead_letter_queue"],
            retry_base_delay=float(os.getenv("WORKER_RETRY_BASE_DELAY", "1.0")),
        )

        def _handle_signal(_signum: int, _frame: Any) -> None:
            logger.info("Shutdown signal received; stopping worker loop.")
            worker.stop()

        signal.signal(signal.SIGINT, _handle_signal)
        signal.signal(signal.SIGTERM, _handle_signal)
        worker.run_forever()


if __name__ == "__main__":
    main()
