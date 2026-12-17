"""Local PDF/DOCX document parser for PULIH evidence (TASK-205).

The tool contract follows specs/02-SRS.md section 5 (`Document Parser Tool`):
``file_path`` and ``mime_type`` in, ``raw_text``/``metadata``/
``structural_warnings`` out. It returns an OCR-compatible superset so
``evidence_ocr_node`` can merge images and documents through one path.

Parsing is fully local and deterministic: no Gemini call, no retry loop, and
no external data egress. Failures degrade to an ``error`` dict instead of
raising, mirroring ``ocr_vision_tool`` (SDD:338-339).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterable

from docx import Document
from langchain_core.tools import tool
from pypdf import PdfReader

MAX_FILE_BYTES = 15 * 1024 * 1024  # FSD:255 — PDF maks 15 MB; DOCX ikut.
_MAX_ERROR_LENGTH = 300

_URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
_PHONE_RE = re.compile(r"(?:\+?62|0)8\d{6,12}\b")
_BANK_RE = re.compile(r"\b\d{8,20}\b")
_NAME_RE = re.compile(
    r"(?:^|\n)[ \t]*(?:nama|name|pemilik\s+rekening|account\s+holder|bank)"
    r"[ \t]*[:=][ \t]*([A-Za-z][A-Za-z\s.'-]{1,60}?)"
    r"(?=\s+\d|\s+https?://|\n|$)",
    re.IGNORECASE,
)

_BLOCKED_AUTHORS = {
    "",
    "author",
    "admin",
    "unknown",
    "user",
    "microsoft office user",
}


def prepare_document(file_path: str, mime_type: str) -> tuple[str, str]:
    """Redaction seam for TASK-401; currently a no-op."""
    return file_path, mime_type


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _dedupe(values: Iterable[str]) -> list[str]:
    cleaned = (str(value).strip() for value in values if str(value).strip())
    return list(dict.fromkeys(cleaned))


def _plausible_name(value: str) -> bool:
    cleaned = value.strip()
    if not cleaned or cleaned.lower() in _BLOCKED_AUTHORS:
        return False
    if any(char.isdigit() for char in cleaned):
        return False
    parts = cleaned.split()
    return 1 <= len(parts) <= 4 and all(
        part.replace("-", "").replace("'", "").isalpha() for part in parts
    )


def _extract_entities(raw_text: str, metadata: dict[str, Any]) -> dict[str, Any]:
    urls = _dedupe(
        value.rstrip(".,;:!?)'\"") for value in _URL_RE.findall(raw_text)
    )
    phones = _dedupe(_PHONE_RE.findall(raw_text))
    banks = [
        value for value in _dedupe(_BANK_RE.findall(raw_text)) if value not in phones
    ]
    names = _dedupe(
        value.rstrip(".,;:!?")
        for value in _NAME_RE.findall(raw_text)
        if _plausible_name(value.rstrip(".,;:!?"))
    )
    if not names:
        author = str(metadata.get("author") or "").strip()
        if _plausible_name(author):
            names = [author]
    return {
        "bank_accounts": banks,
        "phone_numbers": phones,
        "urls": urls,
        "names": names,
        "extracted_text": raw_text,
    }


def _empty_result() -> dict[str, Any]:
    return {
        "raw_text": "",
        "metadata": {},
        "structural_warnings": [],
        "bank_accounts": [],
        "phone_numbers": [],
        "urls": [],
        "names": [],
        "extracted_text": "",
    }


def _error_result(exc: Exception, warnings: list[str] | None = None) -> dict[str, Any]:
    reason = f"{type(exc).__name__}: {str(exc).splitlines()[0] if str(exc) else 'unknown'}"
    result = _empty_result()
    result["error"] = f"Document parsing failed: {reason[:_MAX_ERROR_LENGTH]}"
    result["structural_warnings"] = list(warnings or [])
    return result


def _detect_kind(file_path: str, mime_type: str) -> str | None:
    mime = mime_type.lower()
    suffix = Path(file_path).suffix.lower()
    if "pdf" in mime or suffix == ".pdf":
        return "pdf"
    if "wordprocessingml" in mime or suffix == ".docx":
        return "docx"
    return None


def _meta_value(info: Any, *keys: str) -> Any:
    if info is None:
        return ""
    for key in keys:
        try:
            value = info.get(key) if hasattr(info, "get") else getattr(info, key, None)
        except Exception:  # noqa: BLE001 - metadata is best-effort
            value = None
        if value:
            return _jsonable(value)
    return ""


def _pdf_metadata(reader: PdfReader, encrypted: bool) -> dict[str, Any]:
    info = reader.metadata
    return {
        "page_count": len(reader.pages),
        "title": _meta_value(info, "/Title", "title"),
        "author": _meta_value(info, "/Author", "author"),
        "producer": _meta_value(info, "/Producer", "producer"),
        "encrypted": encrypted,
    }


def _extract_text_from_page(page: Any) -> str:
    """Single page boundary; patched by tests for partial-extraction warnings."""
    return page.extract_text() or ""


def _parse_pdf(path: Path) -> tuple[str, dict[str, Any], list[str]]:
    warnings: list[str] = []
    reader = PdfReader(str(path))
    encrypted = bool(reader.is_encrypted)
    if encrypted:
        warnings.append("encrypted_pdf_empty_password")
        if not reader.decrypt(""):
            locked_metadata = {
                "page_count": 0,
                "title": "",
                "author": "",
                "producer": "",
                "encrypted": True,
            }
            return "", locked_metadata, warnings

    metadata = _pdf_metadata(reader, encrypted=encrypted)
    texts: list[str] = []
    for index, page in enumerate(reader.pages):
        try:
            text = _extract_text_from_page(page).strip()
        except Exception as exc:  # noqa: BLE001 - keep remaining pages
            warnings.append(f"partial_extraction:page_{index + 1}:{type(exc).__name__}")
            continue
        if text:
            texts.append(text)

    raw_text = "\n".join(texts).strip()
    if not raw_text:
        warnings.append("no_text_layer")
    return raw_text, metadata, warnings


def _parse_docx(path: Path) -> tuple[str, dict[str, Any], list[str]]:
    warnings: list[str] = []
    document = Document(str(path))
    paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs]
    table_rows: list[str] = []
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                table_rows.append(" | ".join(cells))

    raw_text = "\n".join(
        value for value in [*paragraphs, *table_rows] if value
    ).strip()
    if not raw_text:
        warnings.append("empty_document")

    core = document.core_properties
    metadata = {
        "paragraph_count": len(document.paragraphs),
        "table_count": len(document.tables),
        "author": _jsonable(core.author),
        "title": _jsonable(core.title),
        "created": _jsonable(core.created),
        "modified": _jsonable(core.modified),
    }
    return raw_text, metadata, warnings


def _run_parse(file_path: str, mime_type: str) -> dict[str, Any]:
    kind = _detect_kind(file_path, mime_type)
    warnings: list[str] = []
    if kind is None:
        warnings.append("unsupported_type")
        return _error_result(ValueError(f"unsupported file type: {mime_type or file_path}"), warnings)

    prepared_path, prepared_mime = prepare_document(file_path, mime_type)
    path = Path(prepared_path)
    try:
        size = path.stat().st_size
    except Exception as exc:  # noqa: BLE001 - tool must degrade, never raise
        return _error_result(exc, warnings)
    if size > MAX_FILE_BYTES:
        warnings.append("oversized_file")
        return _error_result(ValueError(f"file exceeds {MAX_FILE_BYTES} bytes"), warnings)

    try:
        if kind == "pdf" or "pdf" in prepared_mime.lower():
            raw_text, metadata, parsed_warnings = _parse_pdf(path)
        else:
            raw_text, metadata, parsed_warnings = _parse_docx(path)
    except Exception as exc:  # noqa: BLE001 - local parse error degrades safely
        return _error_result(exc, warnings)

    warnings.extend(parsed_warnings)
    result = _empty_result()
    result.update(
        {
            "raw_text": raw_text,
            "metadata": metadata,
            "structural_warnings": warnings,
        }
    )
    result.update(_extract_entities(raw_text, metadata))
    return result


@tool
def document_parser_tool(file_path: str, mime_type: str = "") -> dict:
    """Mengekstrak teks, metadata, dan entitas dari berkas PDF atau DOCX."""
    return _run_parse(file_path, mime_type)
