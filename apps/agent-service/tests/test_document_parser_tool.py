"""TASK-205: local PDF/DOCX parser tool (offline, deterministic)."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from tools.document_parser_tool import document_parser_tool

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def make_pdf(
    path: Path,
    text: str = "",
    *,
    title: str = "Bukti",
    author: str = "Budi",
    encrypted_password: str | None = None,
    pages: int = 1,
) -> None:
    writer = PdfWriter()
    for _ in range(pages):
        page = writer.add_blank_page(width=300, height=200)
        if text:
            font = DictionaryObject(
                {
                    NameObject("/Type"): NameObject("/Font"),
                    NameObject("/Subtype"): NameObject("/Type1"),
                    NameObject("/BaseFont"): NameObject("/Helvetica"),
                }
            )
            page[NameObject("/Resources")] = DictionaryObject(
                {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
            )
            content = DecodedStreamObject()
            content.set_data(f"BT /F1 12 Tf 20 170 Td ({text}) Tj ET".encode("latin-1"))
            page[NameObject("/Contents")] = writer._add_object(content)
    writer.add_metadata({"/Title": title, "/Author": author})
    if encrypted_password:
        writer.encrypt(encrypted_password)
    with path.open("wb") as handle:
        writer.write(handle)


def make_docx(path: Path, *, empty: bool = False) -> None:
    document = Document()
    if not empty:
        document.add_paragraph("Nama: Budi")
        document.add_paragraph("Transfer ke BCA 1234567890")
        document.add_paragraph("WA 081234567890")
        document.add_paragraph("https://scam.example")
        table = document.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Bank"
        table.cell(0, 1).text = "BCA"
    document.core_properties.author = "Budi"
    document.core_properties.title = "Bukti Transfer"
    document.save(str(path))


class DocumentParserToolTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def invoke(self, path: Path, mime: str) -> dict:
        return document_parser_tool.invoke(
            {"file_path": str(path), "mime_type": mime}
        )

    def test_parses_pdf_text_metadata_and_entities(self) -> None:
        path = self.root / "bukti.pdf"
        make_pdf(
            path,
            "Nama: Budi BCA 1234567890 WA 081234567890 https://scam.example",
        )

        result = self.invoke(path, PDF_MIME)

        self.assertNotIn("error", result)
        self.assertEqual(result["structural_warnings"], [])
        self.assertIn("BCA 1234567890", result["raw_text"])
        self.assertEqual(result["extracted_text"], result["raw_text"])
        self.assertEqual(result["metadata"]["page_count"], 1)
        self.assertEqual(result["metadata"]["title"], "Bukti")
        self.assertEqual(result["metadata"]["author"], "Budi")
        self.assertFalse(result["metadata"]["encrypted"])
        self.assertEqual(result["bank_accounts"], ["1234567890"])
        self.assertEqual(result["phone_numbers"], ["081234567890"])
        self.assertEqual(result["urls"], ["https://scam.example"])
        self.assertEqual(result["names"], ["Budi BCA"])

    def test_parses_docx_paragraphs_tables_and_metadata(self) -> None:
        path = self.root / "bukti.docx"
        make_docx(path)

        result = self.invoke(path, DOCX_MIME)

        self.assertNotIn("error", result)
        self.assertEqual(result["structural_warnings"], [])
        self.assertIn("Nama: Budi", result["raw_text"])
        self.assertIn("Bank | BCA", result["raw_text"])
        self.assertEqual(result["metadata"]["paragraph_count"], 4)
        self.assertEqual(result["metadata"]["table_count"], 1)
        self.assertEqual(result["metadata"]["title"], "Bukti Transfer")
        self.assertEqual(result["bank_accounts"], ["1234567890"])
        self.assertEqual(result["phone_numbers"], ["081234567890"])
        self.assertEqual(result["names"], ["Budi"])

    def test_pdf_without_text_layer_warns(self) -> None:
        path = self.root / "scan.pdf"
        make_pdf(path, text="")

        result = self.invoke(path, PDF_MIME)

        self.assertNotIn("error", result)
        self.assertEqual(result["raw_text"], "")
        self.assertIn("no_text_layer", result["structural_warnings"])
        self.assertEqual(result["bank_accounts"], [])

    def test_encrypted_pdf_warns_and_returns_empty_text(self) -> None:
        path = self.root / "locked.pdf"
        make_pdf(path, "rahasia", encrypted_password="s3cret")

        result = self.invoke(path, PDF_MIME)

        self.assertNotIn("error", result)
        self.assertEqual(result["raw_text"], "")
        self.assertIn("encrypted_pdf_empty_password", result["structural_warnings"])
        self.assertTrue(result["metadata"]["encrypted"])

    def test_partial_page_failure_becomes_structural_warning(self) -> None:
        path = self.root / "two-pages.pdf"
        make_pdf(path, pages=2)

        with patch(
            "tools.document_parser_tool._extract_text_from_page",
            side_effect=["Halaman satu", RuntimeError("boom")],
        ):
            result = self.invoke(path, PDF_MIME)

        self.assertNotIn("error", result)
        self.assertEqual(result["raw_text"], "Halaman satu")
        self.assertTrue(
            any(
                warning.startswith("partial_extraction:page_2:RuntimeError")
                for warning in result["structural_warnings"]
            )
        )

    def test_empty_docx_warns(self) -> None:
        path = self.root / "kosong.docx"
        make_docx(path, empty=True)

        result = self.invoke(path, DOCX_MIME)

        self.assertNotIn("error", result)
        self.assertEqual(result["raw_text"], "")
        self.assertIn("empty_document", result["structural_warnings"])

    def test_unsupported_type_returns_error_and_warning(self) -> None:
        path = self.root / "bukti.txt"
        path.write_text("BCA 1234567890", encoding="utf-8")

        result = self.invoke(path, "text/plain")

        self.assertIn("Document parsing failed", result["error"])
        self.assertIn("unsupported_type", result["structural_warnings"])
        self.assertEqual(result["raw_text"], "")
        self.assertEqual(result["bank_accounts"], [])

    def test_missing_file_returns_error_without_raising(self) -> None:
        result = self.invoke(self.root / "tidak-ada.pdf", PDF_MIME)

        self.assertIn("Document parsing failed", result["error"])
        self.assertEqual(result["raw_text"], "")
        self.assertEqual(result["names"], [])

    def test_prepare_document_hook_is_used(self) -> None:
        path = self.root / "bukti.pdf"
        make_pdf(path, "Nama: Budi")

        with patch(
            "tools.document_parser_tool.prepare_document",
            return_value=(str(path), PDF_MIME),
        ) as prepare:
            result = self.invoke(path, PDF_MIME)

        prepare.assert_called_once_with(str(path), PDF_MIME)
        self.assertNotIn("error", result)


if __name__ == "__main__":
    unittest.main()
