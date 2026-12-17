"""LangGraph DAG engine (TASK-201, extended by TASK-202..209).

Topologi mengikuti specs/03-SDD.md section 3.2, dengan tambahan node
`conflict_resolver` dari specs/02-SRS.md section 6.3. Node evidence kini
memanggil OCR gambar (TASK-204) dan parser PDF/DOCX (TASK-205); node
verification memanggil threat lookup (TASK-206); node classification/risk
menghitung skor 0-100 (TASK-207). Gate HITL menyusun draf aksi dan mencatat
keputusan (TASK-208); node report menghasilkan PDF resmi (TASK-209).
"""

from __future__ import annotations

from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph

from models import state as state_models
from models.state import AgentSharedState, ApprovalStatus, RoutingDecision
from tools.document_parser_tool import document_parser_tool
from tools.ocr_vision_tool import ocr_vision_tool
from tools.pdf_report_tool import pdf_report_tool
from tools.threat_lookup_tool import threat_lookup_tool

from .conflict import detect_conflict, resolve_conflict_node
from .hitl import decision_is_logged, feedback_from_decision_log, rejection_note
from .orchestrator import orchestrator_node
from .risk_analysis import classify_threat, compute_risk

ORCHESTRATOR = "orchestrator"
EVIDENCE_OCR = "evidence_ocr"
VERIFICATION = "verification"
CLASSIFICATION_RISK = "classification_risk"
CONFLICT_RESOLVER = "conflict_resolver"
RESPONSE_MITIGATION = "response_mitigation"
HITL_GATE = "hitl_gate"
REPORT_GENERATOR = "report_generator"
AUDIT_LOG_CANCEL = "audit_log_cancel"

NODE_NAMES = (
    ORCHESTRATOR,
    EVIDENCE_OCR,
    VERIFICATION,
    CLASSIFICATION_RISK,
    CONFLICT_RESOLVER,
    RESPONSE_MITIGATION,
    HITL_GATE,
    REPORT_GENERATOR,
    AUDIT_LOG_CANCEL,
)

EDGES = (
    (START, ORCHESTRATOR),
    (ORCHESTRATOR, EVIDENCE_OCR),
    (ORCHESTRATOR, VERIFICATION),
    (EVIDENCE_OCR, VERIFICATION),
    (VERIFICATION, CLASSIFICATION_RISK),
    (CLASSIFICATION_RISK, CONFLICT_RESOLVER),
    (CLASSIFICATION_RISK, RESPONSE_MITIGATION),
    (CONFLICT_RESOLVER, RESPONSE_MITIGATION),
    (RESPONSE_MITIGATION, HITL_GATE),
    (HITL_GATE, REPORT_GENERATOR),
    (HITL_GATE, AUDIT_LOG_CANCEL),
    (REPORT_GENERATOR, END),
    (AUDIT_LOG_CANCEL, END),
)

# Checkpoint deserialization must be explicit: LangGraph will block unknown
# custom types in a future release. TASK-203 reuses this serde for Postgres.
_STATE_TYPES = (
    state_models.AgentSharedState,
    state_models.ExtractedEntities,
    state_models.VerificationResult,
    state_models.RiskAssessmentState,
    state_models.ProposedAction,
    state_models.EvidenceItem,
    state_models.Classification,
    state_models.RiskLevel,
    state_models.ApprovalStatus,
    state_models.RoutingDecision,
)


def checkpoint_serde() -> JsonPlusSerializer:
    """Serializer allowlisting only this project's state types."""
    return JsonPlusSerializer(allowed_msgpack_modules=_STATE_TYPES)


def default_checkpointer() -> MemorySaver:
    """Development checkpointer; TASK-203 replaces it with PostgreSQL."""
    return MemorySaver(serde=checkpoint_serde())


_ENTITY_FIELDS = ("bank_accounts", "phone_numbers", "urls", "names")
_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff")
_DOCUMENT_EXTENSIONS = (".pdf", ".docx")
_DOCUMENT_MIME_MARKERS = ("application/pdf", "wordprocessingml")
_VERIFICATION_TARGETS = (
    ("url", "urls"),
    ("bank_account", "bank_accounts"),
    ("phone", "phone_numbers"),
)


def _is_image_evidence(item: Any) -> bool:
    mime = str(item.mime_type).lower()
    path = str(item.file_path).lower()
    return mime.startswith("image/") or path.endswith(_IMAGE_EXTENSIONS)


def _is_document_evidence(item: Any) -> bool:
    mime = str(item.mime_type).lower()
    path = str(item.file_path).lower()
    return any(marker in mime for marker in _DOCUMENT_MIME_MARKERS) or path.endswith(
        _DOCUMENT_EXTENSIONS
    )


def _dedupe_strings(values: list[str]) -> list[str]:
    cleaned = (str(value).strip() for value in values if str(value).strip())
    return list(dict.fromkeys(cleaned))


def evidence_ocr_node(state: AgentSharedState) -> dict[str, Any]:
    """Run OCR for images and the document parser for PDF/DOCX (TASK-204/205).

    Both tools return the same entity keys, so they share one merge path.
    Failures and structural warnings go to ``error_log`` instead of aborting
    the investigation (PRD:236 graceful degradation).
    """
    patches: list[dict[str, Any]] = []
    issues: list[str] = []

    for item in state.evidence_list:
        if _is_image_evidence(item):
            result = ocr_vision_tool.invoke({"image_path": item.file_path})
        elif _is_document_evidence(item):
            result = document_parser_tool.invoke(
                {"file_path": item.file_path, "mime_type": item.mime_type}
            )
        else:
            continue

        if not isinstance(result, dict):
            result = {}
        if result.get("error"):
            issues.append(f"{item.file_path}: {result['error']}")
            continue
        for warning in result.get("structural_warnings") or []:
            issues.append(f"document_warning:{item.file_path}: {warning}")
        patches.append(result)

    if not patches and not issues:
        return {}

    update: dict[str, Any] = {}
    if patches:
        entities: dict[str, list[str]] = {
            field: list(getattr(state.extracted_entities, field))
            for field in _ENTITY_FIELDS
        }
        texts = [state.extracted_entities.raw_text]
        for patch in patches:
            for field in _ENTITY_FIELDS:
                entities[field].extend(patch.get(field) or [])
            extracted_text = patch.get("extracted_text") or ""
            if extracted_text:
                texts.append(extracted_text)
        for field in _ENTITY_FIELDS:
            entities[field] = _dedupe_strings(entities[field])
        entities["raw_text"] = "\n".join(text for text in texts if text)
        update["extracted_entities"] = entities

    if issues:
        update["error_log"] = [*state.error_log, *issues]
    return update


def verification_node(state: AgentSharedState) -> dict[str, Any]:
    """Check extracted URLs, accounts and phones via threat_lookup_tool (TASK-206).

    Existing results are skipped so a resumed checkpoint does not repeat paid
    or external lookups. Failures still produce an ``Unverified`` result and
    are logged without aborting the investigation (PRD:236).
    """
    results: list[dict[str, Any]] = [
        result.model_dump() if hasattr(result, "model_dump") else dict(result)
        for result in state.verification_results
    ]
    seen = {str(result.get("entity") or "") for result in results}
    errors: list[str] = []

    for entity_type, field in _VERIFICATION_TARGETS:
        for value in getattr(state.extracted_entities, field):
            value = str(value).strip()
            if not value or value in seen:
                continue
            seen.add(value)

            patch = threat_lookup_tool.invoke(
                {"entity_type": entity_type, "entity_value": value}
            )
            if not isinstance(patch, dict):
                patch = {}

            details: dict[str, Any] = {
                "category": patch.get("category") or "",
                "report_count": patch.get("report_count") or 0,
            }
            if patch.get("error"):
                details["error"] = patch["error"]
                errors.append(f"{value}: {patch['error']}")

            results.append(
                {
                    "source": patch.get("source")
                    or ("safe_browsing" if entity_type == "url" else "blacklist_db"),
                    "entity": patch.get("entity") or value,
                    "is_blacklisted": bool(patch.get("is_blacklisted", False)),
                    "threat_score": float(patch.get("threat_score") or 0.0),
                    "details": details,
                }
            )

    update: dict[str, Any] = {}
    if results != [
        result.model_dump() if hasattr(result, "model_dump") else dict(result)
        for result in state.verification_results
    ]:
        update["verification_results"] = results
    if errors:
        update["error_log"] = [
            *state.error_log,
            *(f"verification_error:{error}" for error in errors),
        ]
    return update


def classification_risk_node(state: AgentSharedState) -> dict[str, Any]:
    """Classify the report and score risk 0-100 (TASK-207).

    A meaningful existing classification and an already-completed risk
    assessment are preserved so a resumed checkpoint and the conflict
    resolver keep their inputs (SRS:341, PRD:236).
    """
    update: dict[str, Any] = {}
    classification = classify_threat(state)
    if classification != state.classification:
        update["classification"] = classification.model_dump()
    assessment = compute_risk(state)
    if assessment != state.risk_assessment:
        update["risk_assessment"] = assessment.model_dump()
    return update


def response_mitigation_node(state: AgentSharedState) -> dict[str, Any]:
    """Draft approvable mitigation actions from factual findings (TASK-208)."""
    if state.proposed_actions:
        return {}

    blacklisted = [
        result.entity
        for result in state.verification_results
        if result.is_blacklisted and result.source != "safe_browsing"
    ]
    action_type = (
        "GENERATE_REPORT_AND_BLACKLIST" if blacklisted else "GENERATE_REPORT"
    )
    level = state.risk_assessment.level
    payload = {
        "report_id": state.report_id,
        "risk_score": state.risk_assessment.score,
        "risk_level": getattr(level, "value", level),
        "entities": blacklisted,
    }
    return {
        "proposed_actions": [
            {
                "action_id": f"act-{state.report_id}",
                "action_type": action_type,
                "payload": payload,
                "requires_approval": True,
            }
        ]
    }


def hitl_gate_node(state: AgentSharedState) -> dict[str, Any]:
    """Pause point with `interrupt_before`; records the decision (BR-04, TASK-208)."""
    status = getattr(state.approval_status, "value", state.approval_status)
    if status == "PENDING":
        raise ValueError("HITL gate reached while approval_status is still PENDING")
    if decision_is_logged(state, status):
        return {}
    # Direct `update_state` callers bypass apply_decision; keep an audit trail.
    entry = f"hitl_decision:{status}:{state.report_id}:"
    return {"error_log": [*state.error_log, entry]}


def report_generator_node(state: AgentSharedState) -> dict[str, Any]:
    """Render the official incident PDF after approval (TASK-209, BR-04)."""
    if state.pdf_report_url:
        return {}

    result = pdf_report_tool.invoke({"investigation_state": state.model_dump()})
    if not isinstance(result, dict):
        result = {}
    if result.get("error") or not result.get("pdf_file_path"):
        message = result.get("error") or "unknown PDF generation error"
        return {"error_log": [*state.error_log, f"pdf_report_error:{message}"]}

    return {
        "pdf_report_url": result["download_url"],
        "pdf_checksum": result.get("checksum"),
        "error_log": [
            *state.error_log,
            f"pdf_generated:{result['pdf_file_path']}:{result.get('checksum') or ''}",
        ],
    }


def audit_log_cancel_node(state: AgentSharedState) -> dict[str, Any]:
    """Append-only rejection note in the state audit trail (TASK-208)."""
    feedback = feedback_from_decision_log(state, "REJECTED")
    note = rejection_note(state.report_id, feedback)
    if note in state.error_log:
        return {}
    update: dict[str, Any] = {"error_log": [*state.error_log, note]}
    if state.pdf_report_url:
        update["pdf_report_url"] = None
    return update


def route_evidence(state: AgentSharedState) -> str:
    """Follow the decision persisted by the orchestrator node."""
    decision = state.routing_decision
    value = decision.value if isinstance(decision, RoutingDecision) else str(decision)
    return value if value in (EVIDENCE_OCR, VERIFICATION) else VERIFICATION


def route_after_classification(state: AgentSharedState) -> str:
    """Contradictory technical evidence triggers the conflict resolver."""
    return CONFLICT_RESOLVER if detect_conflict(state) else RESPONSE_MITIGATION


def route_after_hitl(state: AgentSharedState) -> str:
    """Approved/Modified proceeds to generation; Rejected cancels and logs."""
    if state.approval_status in (ApprovalStatus.APPROVED, ApprovalStatus.MODIFIED):
        return REPORT_GENERATOR
    if state.approval_status == ApprovalStatus.REJECTED:
        return AUDIT_LOG_CANCEL
    raise ValueError("HITL gate reached while approval_status is still PENDING")


def build_graph(checkpointer: Any | None = None):
    """Compile the DAG with an in-memory checkpointer by default.

    A checkpointer is required for `interrupt_before`; TASK-203 swaps the
    default MemorySaver for the PostgreSQL checkpointer.
    """
    builder = StateGraph(AgentSharedState)

    builder.add_node(ORCHESTRATOR, orchestrator_node)
    builder.add_node(EVIDENCE_OCR, evidence_ocr_node)
    builder.add_node(VERIFICATION, verification_node)
    builder.add_node(CLASSIFICATION_RISK, classification_risk_node)
    builder.add_node(CONFLICT_RESOLVER, resolve_conflict_node)
    builder.add_node(RESPONSE_MITIGATION, response_mitigation_node)
    builder.add_node(HITL_GATE, hitl_gate_node)
    builder.add_node(REPORT_GENERATOR, report_generator_node)
    builder.add_node(AUDIT_LOG_CANCEL, audit_log_cancel_node)

    builder.add_edge(START, ORCHESTRATOR)
    builder.add_conditional_edges(
        ORCHESTRATOR,
        route_evidence,
        {EVIDENCE_OCR: EVIDENCE_OCR, VERIFICATION: VERIFICATION},
    )
    builder.add_edge(EVIDENCE_OCR, VERIFICATION)
    builder.add_edge(VERIFICATION, CLASSIFICATION_RISK)
    builder.add_conditional_edges(
        CLASSIFICATION_RISK,
        route_after_classification,
        {
            CONFLICT_RESOLVER: CONFLICT_RESOLVER,
            RESPONSE_MITIGATION: RESPONSE_MITIGATION,
        },
    )
    builder.add_edge(CONFLICT_RESOLVER, RESPONSE_MITIGATION)
    builder.add_edge(RESPONSE_MITIGATION, HITL_GATE)
    builder.add_conditional_edges(
        HITL_GATE,
        route_after_hitl,
        {REPORT_GENERATOR: REPORT_GENERATOR, AUDIT_LOG_CANCEL: AUDIT_LOG_CANCEL},
    )
    builder.add_edge(REPORT_GENERATOR, END)
    builder.add_edge(AUDIT_LOG_CANCEL, END)

    return builder.compile(
        checkpointer=checkpointer if checkpointer is not None else default_checkpointer(),
        interrupt_before=[HITL_GATE],
    )


def topology() -> dict[str, Any]:
    """Small introspection helper used by tests and later diagnostics."""
    return {
        "nodes": list(NODE_NAMES),
        "edges": [{"from": src, "to": dst} for src, dst in EDGES],
        "interrupt_before": [HITL_GATE],
    }
