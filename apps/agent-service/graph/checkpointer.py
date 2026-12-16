"""Checkpointer selection for LangGraph persistence (TASK-203).

Modes (``CHECKPOINTER_MODE``):
  * ``auto`` (default): try PostgreSQL, fall back to in-memory on failure.
  * ``postgres``: PostgreSQL required; fail fast on any connection/setup error.
  * ``memory``: force in-memory, useful for lightweight tests.

The in-memory fallback is observable through ``/health`` so production can
alert on ``persistent: false`` instead of relying only on log warnings.
"""

from __future__ import annotations

import logging
import os
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Generator
from urllib.parse import urlparse

from dotenv import load_dotenv
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg import Connection
from psycopg.rows import dict_row

from .dag import checkpoint_serde, default_checkpointer

logger = logging.getLogger(__name__)

VALID_MODES = frozenset({"auto", "postgres", "memory"})
_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"


@dataclass(frozen=True)
class CheckpointerInfo:
    mode: str
    persistent: bool
    host: str | None = None
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "persistent": self.persistent,
            "host": self.host,
            "error": self.error,
        }


def _safe_host(dsn: str) -> str:
    try:
        parsed = urlparse(dsn)
        return f"{parsed.hostname or 'unknown'}:{parsed.port or 5432}"
    except ValueError:
        return "unknown"


def _redact(message: str, dsn: str | None) -> str:
    if dsn:
        try:
            password = urlparse(dsn).password
            if password:
                message = message.replace(password, "***")
        except ValueError:
            pass
    return message[:300]


def _memory_info(reason: str, host: str | None = None) -> CheckpointerInfo:
    logger.warning(
        "checkpointer_fallback mode=memory host=%s reason=%s",
        host or "none",
        reason.splitlines()[0] if reason else "unknown",
    )
    return CheckpointerInfo(mode="memory", persistent=False, host=host, error=reason)


@contextmanager
def create_checkpointer(
    dsn: str | None = None, mode: str | None = None
) -> Generator[tuple[Any, CheckpointerInfo], None, None]:
    """Yield ``(saver, info)`` and close the Postgres connection on exit."""
    load_dotenv(_ENV_PATH)
    selected = (mode or os.getenv("CHECKPOINTER_MODE", "auto")).strip().lower()
    if selected not in VALID_MODES:
        raise ValueError(
            f"CHECKPOINTER_MODE must be one of {sorted(VALID_MODES)}, got {selected!r}"
        )

    if selected == "memory":
        yield default_checkpointer(), CheckpointerInfo(
            mode="memory",
            persistent=False,
            error="forced by CHECKPOINTER_MODE=memory",
        )
        return

    connection_string = dsn if dsn is not None else os.getenv("DATABASE_URL")
    if not connection_string:
        yield default_checkpointer(), _memory_info("DATABASE_URL is not set")
        return

    host = _safe_host(connection_string)
    try:
        with Connection.connect(
            connection_string,
            autocommit=True,
            prepare_threshold=0,
            row_factory=dict_row,
        ) as conn:
            saver = PostgresSaver(conn, serde=checkpoint_serde())
            saver.setup()
            yield saver, CheckpointerInfo(mode="postgres", persistent=True, host=host)
    except Exception as exc:  # noqa: BLE001 - fallback is an explicit product decision
        reason = _redact(f"{type(exc).__name__}: {exc}", connection_string)
        if selected == "postgres":
            logger.error("checkpointer_error mode=postgres host=%s reason=%s", host, reason)
            raise
        yield default_checkpointer(), _memory_info(reason, host)
