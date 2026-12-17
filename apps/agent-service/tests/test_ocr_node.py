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

    def test_pdf_and_docx_are_parsed_by_document_tool(self) -> None:
        current = state(
            [
                evidence("/tmp/a.pdf", "application/pdf"),
                evidence(
                    "/tmp/b.docx",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ),
            ]
        )
        document_patch = {
            "bank_accounts": ["555"],
            "phone_numbers": [],
            "urls": [],
            "names": ["BCA"],
            "extracted_text": "Isi dokumen",
            "raw_text": "Isi dokumen",
            "metadata": {"page_count": 1},
            "structural_warnings": [],
        }
        with patch("graph.dag.ocr_vision_tool") as ocr, patch(
            "graph.dag.document_parser_tool"
        ) as parser:
            parser.invoke.side_effect = [document_patch, document_patch]
            patch_result = evidence_ocr_node(current)

        updated = current.apply_update(patch_result)
        ocr.invoke.assert_not_called()
        self.assertEqual(parser.invoke.call_count, 2)
        self.assertEqual(
            parser.invoke.call_args_list[0].args[0],
            {"file_path": "/tmp/a.pdf", "mime_type": "application/pdf"},
        )
        self.assertEqual(updated.extracted_entities.bank_accounts, ["555"])
        self.assertEqual(updated.extracted_entities.names, ["BCA"])
        self.assertEqual(updated.extracted_entities.raw_text, "Isi dokumen\nIsi dokumen")
        self.assertEqual(updated.error_log, [])

    def test_document_warning_is_logged_and_text_still_merged(self) -> None:
        current = state([evidence("/tmp/a.pdf", "application/pdf")])
        document_patch = {
            "bank_accounts": [],
            "phone_numbers": [],
            "urls": [],
            "names": [],
            "extracted_text": "Isi scan",
            "raw_text": "Isi scan",
            "metadata": {"page_count": 1},
            "structural_warnings": ["no_text_layer"],
        }
        with patch("graph.dag.ocr_vision_tool") as ocr, patch(
            "graph.dag.document_parser_tool"
        ) as parser:
            parser.invoke.return_value = document_patch
            patch_result = evidence_ocr_node(current)

        updated = current.apply_update(patch_result)
        ocr.invoke.assert_not_called()
        self.assertEqual(updated.extracted_entities.raw_text, "Isi scan")
        self.assertEqual(
            updated.error_log,
            ["document_warning:/tmp/a.pdf: no_text_layer"],
        )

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
