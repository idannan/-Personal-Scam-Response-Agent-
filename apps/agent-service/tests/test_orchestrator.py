"""TASK-202: metadata-based orchestrator routing."""

import unittest

from graph import EVIDENCE_OCR, VERIFICATION, build_graph, decide_route, orchestrator_node
from models.state import AgentSharedState, RoutingDecision


def make_state(**overrides) -> AgentSharedState:
    values = {
        "report_id": "rep-202",
        "user_id": "usr-202",
        "thread_id": "thread-202",
    }
    values.update(overrides)
    return AgentSharedState(**values)


def evidence(mime: str, path: str = "bukti.bin") -> dict:
    return {"file_path": path, "sha256": "b" * 64, "mime_type": mime}


class OrchestratorTest(unittest.TestCase):
    def test_image_evidence_has_priority_over_url_entity(self) -> None:
        state = make_state(
            evidence_list=[evidence("image/png", "struk.png")],
            extracted_entities={"urls": ["https://scam.example"]},
        )
        decision, reason = decide_route(state)
        self.assertEqual(decision, RoutingDecision.EVIDENCE_OCR)
        self.assertIn("evidence_metadata", reason)

    def test_pdf_and_docx_go_to_ocr(self) -> None:
        for mime, path in (
            ("application/pdf", "struk.pdf"),
            (
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "chat.docx",
            ),
        ):
            with self.subTest(mime=mime):
                decision, _ = decide_route(
                    make_state(evidence_list=[evidence(mime, path)])
                )
                self.assertEqual(decision, RoutingDecision.EVIDENCE_OCR)

    def test_txt_evidence_skips_ocr(self) -> None:
        decision, reason = decide_route(make_state(evidence_list=[evidence("text/plain")]))
        self.assertEqual(decision, RoutingDecision.VERIFICATION)
        self.assertIn("no_signal", reason)

    def test_url_entity_and_raw_text_url_go_to_verification(self) -> None:
        for entities in (
            {"urls": ["https://scam.example"]},
            {"raw_text": "Klik http://scam.example sekarang"},
        ):
            with self.subTest(entities=entities):
                decision, reason = decide_route(
                    make_state(extracted_entities=entities)
                )
                self.assertEqual(decision, RoutingDecision.VERIFICATION)
                self.assertIn("url", reason)

    def test_bank_and_phone_go_to_verification(self) -> None:
        for entities in (
            {"bank_accounts": ["1234567890"]},
            {"phone_numbers": ["081234567890"]},
            {"raw_text": "Transfer ke rekening 1234567890"},
        ):
            with self.subTest(entities=entities):
                decision, reason = decide_route(
                    make_state(extracted_entities=entities)
                )
                self.assertEqual(decision, RoutingDecision.VERIFICATION)
                self.assertIn("bank_account_or_phone", reason)

    def test_empty_state_defaults_to_verification(self) -> None:
        decision, reason = decide_route(make_state())
        self.assertEqual(decision, RoutingDecision.VERIFICATION)
        self.assertEqual(reason, "no_signal:default_verification")

    def test_orchestrator_node_persists_decision(self) -> None:
        patch = orchestrator_node(
            make_state(evidence_list=[evidence("image/jpeg", "ss.jpg")])
        )
        self.assertEqual(patch["routing_decision"], RoutingDecision.EVIDENCE_OCR)
        self.assertIn("evidence_metadata", patch["routing_reason"])
        with self.assertRaisesRegex(ValueError, "thread_id is required"):
            orchestrator_node(make_state(thread_id=""))

    def test_graph_follows_persisted_decision(self) -> None:
        graph = build_graph()
        seen: list[str] = []
        for update in graph.stream(
            make_state(extracted_entities={"urls": ["https://scam.example"]}),
            {"configurable": {"thread_id": "thread-url-only"}},
            stream_mode="updates",
        ):
            seen.extend(update.keys())
        self.assertEqual(seen[0], "orchestrator")
        self.assertNotIn(EVIDENCE_OCR, seen)
        self.assertIn(VERIFICATION, seen)


if __name__ == "__main__":
    unittest.main()
