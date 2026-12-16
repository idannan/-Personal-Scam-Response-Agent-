"""TASK-204: evidence_ocr_node aggregation and graceful degradation."""

import unittest
from unittest.mock import patch

from graph.dag import evidence_ocr_node
from models.state import AgentSharedState


def evidence(path: str, mime: str) -> dict:
    return {"file_path": path, "sha256": "a" * 64, "mime_type": mime}


def state(evidence_list: list[dict]) -> AgentSharedState:
    return AgentSharedState(
        report_id="rep-204",
        user_id="usr-204",
        thread_id="thread-204",
        evidence_list=evidence_list,
    )


def success(names: list[str], text: str) -> dict:
    return {
        "bank_accounts": ["1234567890"],
        "phone_numbers": ["081234567890"],
        "urls": ["https://scam.example"],
        "names": names,
        "extracted_text": text,
    }


class OCRNodeTest(unittest.TestCase):
    def test_merges_and_deduplicates_image_results(self) -> None:
        initial = state(
            [
                evidence("/tmp/a.png", "image/png"),
                evidence("/tmp/b.jpg", "image/jpeg"),
            ]
        ).apply_update(
            {"extracted_entities": {"bank_accounts": ["999"], "raw_text": "Awal."}}
        )
        with patch("graph.dag.ocr_vision_tool") as tool:
            tool.invoke.side_effect = [
                success(["Budi"], "Teks A"),
                success(["Budi", "BCA"], "Teks B"),
            ]
            patch_result = evidence_ocr_node(initial)

        updated = initial.apply_update(patch_result)
        self.assertEqual(tool.invoke.call_count, 2)
        self.assertEqual(updated.extracted_entities.bank_accounts, ["999", "1234567890"])
        self.assertEqual(updated.extracted_entities.names, ["Budi", "BCA"])
        self.assertEqual(updated.extracted_entities.raw_text, "Awal.\nTeks A\nTeks B")
        self.assertEqual(updated.error_log, [])

    def test_pdf_and_docx_are_left_for_task_205(self) -> None:
        current = state(
            [
                evidence("/tmp/a.pdf", "application/pdf"),
                evidence(
                    "/tmp/b.docx",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ),
            ]
        )
        with patch("graph.dag.ocr_vision_tool") as tool:
            self.assertEqual(evidence_ocr_node(current), {})
        tool.invoke.assert_not_called()

    def test_ocr_failure_is_logged_without_aborting(self) -> None:
        current = state([evidence("/tmp/missing.png", "image/png")])
        with patch("graph.dag.ocr_vision_tool") as tool:
            tool.invoke.return_value = {
                "error": "OCR execution failed: boom",
                "extracted_text": "",
            }
            patch_result = evidence_ocr_node(current)

        self.assertNotIn("extracted_entities", patch_result)
        self.assertEqual(len(patch_result["error_log"]), 1)
        self.assertIn("missing.png", patch_result["error_log"][0])
        self.assertIn("boom", patch_result["error_log"][0])


if __name__ == "__main__":
    unittest.main()
