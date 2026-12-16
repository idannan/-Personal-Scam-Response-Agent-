"""TASK-203: checkpointer selection, fallback and PostgreSQL persistence."""

import os
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from dotenv import load_dotenv
from fastapi.testclient import TestClient
from psycopg import Connection

from graph import build_graph, create_checkpointer
from main import app
from models.state import AgentSharedState

_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(_ENV_PATH)
DSN = os.getenv("DATABASE_URL")


def state(thread_id: str) -> AgentSharedState:
    return AgentSharedState(report_id="rep-203", user_id="usr-203", thread_id=thread_id)


def config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


def value(snapshot, key: str):
    raw = snapshot.values[key]
    return raw.value if hasattr(raw, "value") else raw


class SelectionTest(unittest.TestCase):
    def test_invalid_mode_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "CHECKPOINTER_MODE"):
            with create_checkpointer(mode="magic"):
                pass

    def test_memory_mode_is_explicit(self) -> None:
        with patch.dict(os.environ, {"CHECKPOINTER_MODE": "memory"}):
            with create_checkpointer() as (saver, info):
                self.assertEqual(info.mode, "memory")
                self.assertFalse(info.persistent)
                self.assertIn("forced", info.error)
                graph = build_graph(checkpointer=saver)
                graph.invoke(state("thread-memory-mode"), config("thread-memory-mode"))
                self.assertEqual(
                    value(graph.get_state(config("thread-memory-mode")), "approval_status"),
                    "PENDING",
                )

    def test_auto_without_dsn_falls_back(self) -> None:
        with patch.dict(os.environ, {"CHECKPOINTER_MODE": "auto", "DATABASE_URL": ""}):
            with self.assertLogs("graph.checkpointer", level="WARNING") as logs:
                with create_checkpointer() as (saver, info):
                    self.assertEqual(info.mode, "memory")
                    self.assertFalse(info.persistent)
                    self.assertIn("DATABASE_URL is not set", info.error)
                    self.assertIsNotNone(saver)
            self.assertIn("checkpointer_fallback", "\n".join(logs.output))

    def test_postgres_mode_fails_fast_on_bad_dsn(self) -> None:
        bad_dsn = "postgresql://pulih:bad@127.0.0.1:1/pulih"
        with self.assertRaises(Exception):
            with create_checkpointer(dsn=bad_dsn, mode="postgres"):
                pass

    def test_auto_with_bad_dsn_falls_back(self) -> None:
        bad_dsn = "postgresql://pulih:bad@127.0.0.1:1/pulih"
        with self.assertLogs("graph.checkpointer", level="WARNING"):
            with create_checkpointer(dsn=bad_dsn, mode="auto") as (saver, info):
                self.assertEqual(info.mode, "memory")
                self.assertFalse(info.persistent)
                self.assertNotIn("bad", str(info.error))
                self.assertIsNotNone(saver)


@unittest.skipUnless(DSN, "DATABASE_URL is not configured")
class PostgresPersistenceTest(unittest.TestCase):
    def test_setup_creates_checkpoint_tables(self) -> None:
        with create_checkpointer(dsn=DSN, mode="postgres") as (_, info):
            self.assertEqual(info.mode, "postgres")
            self.assertTrue(info.persistent)

        with Connection.connect(DSN) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema='public' AND table_name LIKE 'checkpoint%' "
                    "ORDER BY 1"
                )
                tables = {row[0] for row in cursor.fetchall()}
        self.assertTrue(
            {"checkpoints", "checkpoint_blobs", "checkpoint_writes"} <= tables,
            tables,
        )

    def test_state_survives_new_graph_instance(self) -> None:
        thread_id = f"task203-{uuid.uuid4().hex}"
        cfg = config(thread_id)

        with create_checkpointer(dsn=DSN, mode="postgres") as (saver, _):
            graph = build_graph(checkpointer=saver)
            graph.invoke(state(thread_id), cfg)
            self.assertEqual(graph.get_state(cfg).next, ("hitl_gate",))

        with create_checkpointer(dsn=DSN, mode="postgres") as (saver2, _):
            try:
                graph2 = build_graph(checkpointer=saver2)
                snapshot = graph2.get_state(cfg)
                self.assertIsNotNone(snapshot)
                self.assertEqual(snapshot.next, ("hitl_gate",))
                self.assertEqual(value(snapshot, "routing_decision"), "verification")

                graph2.update_state(cfg, {"approval_status": "APPROVED"})
                final = graph2.invoke(None, cfg)
                self.assertEqual(final["approval_status"], "APPROVED")
            finally:
                saver2.delete_thread(thread_id)

    def test_health_reports_active_checkpointer(self) -> None:
        with TestClient(app) as client:
            body = client.get("/health").json()
        self.assertEqual(body["status"], "ok")
        checkpointer = body["checkpointer"]
        self.assertIn(checkpointer["mode"], {"postgres", "memory"})
        self.assertIsInstance(checkpointer["persistent"], bool)
        if checkpointer["mode"] == "postgres":
            self.assertTrue(checkpointer["persistent"])


if __name__ == "__main__":
    unittest.main()
