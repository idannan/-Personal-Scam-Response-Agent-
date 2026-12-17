"""Official incident PDF report tool for PULIH (TASK-209).

Contract: SRS:295-301 ``pdf_report_tool(investigation_state)`` returns
``{pdf_file_path, download_url, checksum}``. Content follows PRD:141 and
FSD:157-162. BR-04 is enforced here: no PDF without an APPROVED/MODIFIED
decision in the state audit trail.

The file is written to a local, gitignored directory. ``download_url`` is the
planned OpenAPI:263 path; the authenticated storage endpoint belongs to
TASK-303. Tests patch ``_output_dir``/``_write_pdf`` so they stay offline.
"""

from __future__ import annotations

import hashlib
import html
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from langchain_core.tools import tool
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

_APPROVED_DECISIONS = frozenset({"APPROVED", "MODIFIED"})
_DOWNLOAD_TEMPLATE = "/api/v1/reports/{report_id}/download"
_MAX_TEXT_LENGTH = 4000
_MAX_ERROR_LENGTH = 300
_UNSAFE_FILENAME = re.compile(r"[^A-Za-z0-9_.-]")


def _output_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "storage" / "reports"


def _value(value: Any) -> str:
    """Normalize enums and missing values into plain text."""
    if value is None:
        return ""
    return str(getattr(value, "value", value))


def _escape(value: Any) -> str:
    text = _value(value).replace("\n", "<br/>")
    return html.escape(text)


def _approval_from_log(state: dict[str, Any]) -> dict[str, str]:
    for entry in reversed(state.get("error_log") or []):
        text = _value(entry)
        if text.startswith("hitl_decision:"):
            parts = text.split(":", 3)
            return {
                "decision": parts[1] if len(parts) > 1 else "",
                "feedback": parts[3] if len(parts) > 3 else "",
            }
    return {}


def _list_of(value: Any) -> list[Any]:
    return list(value) if isinstance(value, (list, tuple)) else []


def _sections(
    state: dict[str, Any], approval: dict[str, str]
) -> list[tuple[str, list[str]]]:
    risk = state.get("risk_assessment") or {}
    if not isinstance(risk, dict):
        risk = {}
    classification = state.get("classification") or {}
    if not isinstance(classification, dict):
        classification = {}
    entities = state.get("extracted_entities") or {}
    if not isinstance(entities, dict):
        entities = {}
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    status = _value(state.get("approval_status"))

    identification = [
        f"ID Laporan: {_value(state.get('report_id')) or '-'}",
        f"Versi investigasi: {_value(state.get('version')) or 'v1.0'}",
        f"Dibuat: {generated}",
        f"Status persetujuan: {status}",
    ]

    summary = [
        f"Kategori: {_value(classification.get('category')) or 'UNKNOWN'}",
        f"Confidence klasifikasi: {_value(classification.get('confidence')) or '0.0'}",
        f"Ringkasan: {_value(risk.get('summary')) or 'Tidak ada ringkasan.'}",
    ]

    evidence: list[str] = []
    for item in _list_of(state.get("evidence_list")):
        item = item if isinstance(item, dict) else {}
        name = Path(_value(item.get("file_path")) or "-").name
        evidence.append(f"Bukti: {name} ({_value(item.get('mime_type')) or '-'})")
    for field, label in (
        ("urls", "URL"),
        ("bank_accounts", "Rekening"),
        ("phone_numbers", "Telepon"),
        ("names", "Nama/Bank"),
    ):
        for value in _list_of(entities.get(field)):
            evidence.append(f"{label}: {_value(value)}")
    for result in _list_of(state.get("verification_results")):
        result = result if isinstance(result, dict) else {}
        details = result.get("details") or {}
        details = details if isinstance(details, dict) else {}
        evidence.append(
            f"Verifikasi {_value(result.get('source')) or '-'} — "
            f"{_value(result.get('entity')) or '-'}: "
            f"{'blacklist/berbahaya' if result.get('is_blacklisted') else 'tidak ditemukan'}, "
            f"skor {_value(result.get('threat_score')) or '0.0'}, "
            f"kategori {_value(details.get('category')) or '-'}, "
            f"laporan {_value(details.get('report_count')) or '0'}"
        )
    raw_text = _value(entities.get("raw_text"))
    if raw_text:
        evidence.append(
            "Cuplikan teks: "
            + (raw_text[:_MAX_TEXT_LENGTH] + "…" if len(raw_text) > _MAX_TEXT_LENGTH else raw_text)
        )
    if not evidence:
        evidence.append("Tidak ada berkas bukti atau entitas teknis yang terekstraksi.")

    indicators = _list_of(risk.get("indicators"))
    assessment = [
        f"Skor risiko: {_value(risk.get('score')) or '0'}/100",
        f"Tingkat risiko: {_value(risk.get('level')) or 'UNDETERMINED'}",
        f"AI confidence: {_value(risk.get('confidence')) or '0.0'}",
        "Indikator ancaman:",
    ]
    assessment.extend(f"- {_value(item)}" for item in indicators)
    if not indicators:
        assessment.append("- Tidak ada indikator yang tercatat.")

    actions = _list_of(state.get("proposed_actions"))
    approval_log = [
        f"Keputusan: {_value(approval.get('decision')) or status}",
        f"Catatan pengguna: {_value(approval.get('feedback')) or '-'}",
        "Aksi yang diotorisasi:",
    ]
    for action in actions:
        action = action if isinstance(action, dict) else {}
        approval_log.append(f"- {_value(action.get('action_type')) or '-'}")
    if not actions:
        approval_log.append("- Tidak ada aksi eksternal yang diusulkan.")

    return [
        ("Identifikasi Laporan", identification),
        ("Ringkasan", summary),
        ("Temuan Bukti", evidence),
        ("Penilaian Risiko", assessment),
        ("Log Persetujuan", approval_log),
    ]


def _write_pdf(
    path: Path, report_id: str, sections: list[tuple[str, list[str]]]
) -> None:
    """Single rendering boundary; patched by tests to stay offline."""
    path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    heading = ParagraphStyle(
        "PulihHeading",
        parent=styles["Heading2"],
        spaceBefore=10,
        spaceAfter=4,
        textColor=colors.HexColor("#12395B"),
    )
    body = ParagraphStyle(
        "PulihBody",
        parent=styles["BodyText"],
        fontSize=9,
        leading=12,
    )
    story: list[Any] = [
        Paragraph("LAPORAN INSIDEN RESMI PULIH", styles["Title"]),
        Paragraph(f"Dokumen: {_escape(report_id)}", body),
        Spacer(1, 4 * mm),
    ]
    for title, lines in sections:
        story.append(Paragraph(_escape(title), heading))
        for line in lines:
            story.append(Paragraph(_escape(line), body))
        story.append(Spacer(1, 2 * mm))

    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        title=f"Laporan Insiden PULIH - {report_id}",
        author="PULIH Agent Service",
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    doc.build(story)


def _error(message: str) -> dict[str, str]:
    return {
        "pdf_file_path": "",
        "download_url": "",
        "checksum": "",
        "error": message[:_MAX_ERROR_LENGTH],
    }


@tool
def pdf_report_tool(investigation_state: dict) -> dict:
    """Susun laporan PDF resmi dari state investigasi yang sudah disetujui."""
    state = investigation_state if isinstance(investigation_state, dict) else {}
    report_id = _value(state.get("report_id")).strip()
    if not report_id:
        return _error("PDF generation requires a report_id")

    status = _value(state.get("approval_status")).upper()
    if status not in _APPROVED_DECISIONS:
        return _error("PDF generation requires APPROVED or MODIFIED status (BR-04)")

    approval = _approval_from_log(state)
    if _value(approval.get("decision")).upper() not in _APPROVED_DECISIONS:
        return _error("approval audit trail is missing (BR-04)")

    safe_id = _UNSAFE_FILENAME.sub("_", report_id)
    try:
        directory = _output_dir()
        path = directory / f"{safe_id}.pdf"
        _write_pdf(path, report_id, _sections(state, approval))
        checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    except Exception as exc:  # noqa: BLE001 - degrade instead of failing the graph
        return _error(f"PDF generation failed: {type(exc).__name__}: {exc}")

    return {
        "pdf_file_path": str(path),
        "download_url": _DOWNLOAD_TEMPLATE.format(report_id=report_id),
        "checksum": checksum,
    }
