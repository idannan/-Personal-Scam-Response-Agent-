"""TASK-209: pdf_report_tool contract and content (offline)."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfReader

from tools.pdf_report_tool import _escape, _output_dir, pdf_report_tool


def base_state(**overrides) -> dict:
    state = {
        "report_id": "rep-209",
        "approval_status": "APPROVED",
        "error_log": ["hitl_decision:APPROVED:rep-209:setuju"],
        "extracted_entities": {
            "raw_text": "Transfer ke 1234567890 lalu kirim OTP <script>alert(1)</script>",
            "bank_accounts": ["1234567890"],
            "phone_numbers": ["08123456789"],
        },
        "verification_results": [
            {
                "source": "blacklist_db",
                "entity": "1234567890",
                "is_blacklisted": True,
                "threat_score": 1.0,
                "details": {"category": "Fake Transfer", "report_count": 5},
            }
        ],
        "classification": {"category": "fake_transfer", "confidence": 0.9},
        "risk_assessment": {
            "score": 95,
            "level": "HIGH",
            "confidence": 0.95,
            "indicators": ["Rekening masuk blacklist", "Pesan meminta kode OTP"],
            "summary": "Indikasi penipuan transfer dengan permintaan OTP.",
        },
        "proposed_actions": [
            {
                "action_id": "act-rep-209",
                "action_type": "GENERATE_REPORT_AND_BLACKLIST",
                "payload": {},
                "requires_approval": True,
            }
        ],
    }
    state.update(overrides)
    return state


class PdfReportToolTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        patcher = patch(
            "tools.pdf_report_tool._output_dir", return_value=self.directory
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def invoke(self, state: dict) -> dict:
        return pdf_report_tool.invoke({"investigation_state": state})

    def test_contract_keys_and_pdf_magic(self) -> None:
        result = self.invoke(base_state())

        self.assertEqual(set(result), {"pdf_file_path", "download_url", "checksum"})
        path = Path(result["pdf_file_path"])
        self.assertTrue(path.exists())
        self.assertEqual(path.read_bytes()[:5], b"%PDF-")
        self.assertEqual(
            result["download_url"], "/api/v1/reports/rep-209/download"
        )

    def test_checksum_matches_file(self) -> None:
        result = self.invoke(base_state())
        path = Path(result["pdf_file_path"])

        self.assertEqual(
            result["checksum"], hashlib.sha256(path.read_bytes()).hexdigest()
        )

    def test_pdf_contains_required_sections(self) -> None:
        result = self.invoke(base_state())
        text = "\n".join(
            page.extract_text() or "" for page in PdfReader(result["pdf_file_path"]).pages
        )

        for required in (
            "LAPORAN INSIDEN RESMI PULIH",
            "rep-209",
            "Identifikasi Laporan",
            "Ringkasan",
            "Temuan Bukti",
            "Penilaian Risiko",
            "Log Persetujuan",
            "fake_transfer",
            "95/100",
            "1234567890",
            "setuju",
            "GENERATE_REPORT_AND_BLACKLIST",
        ):
            self.assertIn(required, text)

    def test_markup_is_escaped_and_text_truncated(self) -> None:
        long_text = "A" * 4500
        state = base_state(
            extracted_entities={"raw_text": "<b>" + long_text + "</b>"}
        )
        result = self.invoke(state)
        text = "\n".join(
            page.extract_text() or "" for page in PdfReader(result["pdf_file_path"]).pages
        )

        self.assertEqual(_escape("<b>"), "&lt;b&gt;")
        # reportlab decodes entities when extracting text; the tag stays literal
        # instead of being interpreted as markup.
        self.assertIn("<b>", text)
        self.assertLess(len(text), 6000)
        self.assertIn("…", text)

    def test_br04_blocks_pending_state(self) -> None:
        result = self.invoke(base_state(approval_status="PENDING"))

        self.assertIn("BR-04", result["error"])
        self.assertFalse(result["pdf_file_path"])
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_br04_blocks_missing_audit_trail(self) -> None:
        result = self.invoke(base_state(error_log=[]))

        self.assertIn("audit trail", result["error"])
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_br04_blocks_rejected_even_with_forged_log(self) -> None:
        result = self.invoke(
            base_state(
                approval_status="REJECTED",
                error_log=["hitl_decision:APPROVED:rep-200:forged"],
            )
        )

        self.assertIn("BR-04", result["error"])
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_modified_decision_is_accepted(self) -> None:
        state = base_state(
            approval_status="MODIFIED",
            error_log=["hitl_decision:MODIFIED:rep-209:ubah penerima"],
        )
        result = self.invoke(state)

        self.assertNotIn("error", result)
        self.assertTrue(Path(result["pdf_file_path"]).exists())

    def test_missing_report_id_degrades(self) -> None:
        result = self.invoke(base_state(report_id=""))

        self.assertIn("report_id", result["error"])
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_render_failure_degrades_without_raising(self) -> None:
        with patch(
            "tools.pdf_report_tool._write_pdf", side_effect=RuntimeError("boom")
        ):
            result = self.invoke(base_state())

        self.assertIn("RuntimeError", result["error"])
        self.assertFalse(result["checksum"])

    def test_unsafe_report_id_is_sanitized(self) -> None:
        result = self.invoke(base_state(report_id="../../etc/passwd"))

        path = Path(result["pdf_file_path"])
        self.assertEqual(path.name, ".._.._etc_passwd.pdf")
        self.assertEqual(path.parent, self.directory)


if __name__ == "__main__":
    unittest.main()
