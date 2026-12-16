"""LangGraph DAG engine (TASK-201).

Topologi mengikuti specs/03-SDD.md section 3.2. Node di sini adalah
kerangka deterministik: tools, LLM, risk scoring, PDF, dan HITL penuh
diimplementasikan di TASK-202 sampai TASK-209. Yang dikerjakan task ini
adalah state schema, node/edge, conditional routing, interrupt gate,
serta kompilasi graph yang siap dipakai FastAPI.

TASK-203 akan mengganti MemorySaver dengan PostgreSQL checkpointer.
"""

from __future__ import annotations

from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph

from models import state as state_models
from models.state import AgentSharedState, ApprovalStatus

ORCHESTRATOR = "orchestrator"
EVIDENCE_OCR = "evidence_ocr"
VERIFICATION = "verification"
CLASSIFICATION_RISK = "classification_risk"
RESPONSE_MITIGATION = "response_mitigation"
HITL_GATE = "hitl_gate"
REPORT_GENERATOR = "report_generator"
AUDIT_LOG_CANCEL = "audit_log_cancel"

NODE_NAMES = (
    ORCHESTRATOR,
    EVIDENCE_OCR,
    VERIFICATION,
    CLASSIFICATION_RISK,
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
    (CLASSIFICATION_RISK, RESPONSE_MITIGATION),
    (RESPONSE_MITIGATION, HITL_GATE),
    (HITL_GATE, REPORT_GENERATOR),
    (HITL_GATE, AUDIT_LOG_CANCEL),
    (REPORT_GENERATOR, END),
    (AUDIT_LOG_CANCEL, END),
)

_OCR_MIME_TYPES = ("image/", "application/pdf", "wordprocessingml")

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
)


def checkpoint_serde() -> JsonPlusSerializer:
    """Serializer allowlisting only this project's state types."""
    return JsonPlusSerializer(allowed_msgpack_modules=_STATE_TYPES)


def default_checkpointer() -> MemorySaver:
    """Development checkpointer; TASK-203 replaces it with PostgreSQL."""
    return MemorySaver(serde=checkpoint_serde())


def orchestrator_node(state: AgentSharedState) -> dict[str, Any]:
    """Entry node. TASK-202 will replace this with full routing logic."""
    if not state.thread_id:
        raise ValueError("thread_id is required to run an investigation")
    return {}


def evidence_ocr_node(state: AgentSharedState) -> dict[str, Any]:
    """Placeholder for ocr_vision_tool / document_parser_tool (TASK-204/205)."""
    return {}


def verification_node(state: AgentSharedState) -> dict[str, Any]:
    """Placeholder for threat_lookup_tool (TASK-206)."""
    return {}


def classification_risk_node(state: AgentSharedState) -> dict[str, Any]:
    """Placeholder for risk scoring 0-100 and indicators (TASK-207)."""
    return {}


def response_mitigation_node(state: AgentSharedState) -> dict[str, Any]:
    """Draft the minimal approvable action until TASK-208 owns this node."""
    if state.proposed_actions:
        return {}
    return {
        "proposed_actions": [
            {
                "action_id": f"act-{state.report_id}",
                "action_type": "GENERATE_REPORT",
                "payload": {},
                "requires_approval": True,
            }
        ]
    }


def hitl_gate_node(state: AgentSharedState) -> dict[str, Any]:
    """Pause point. The graph is compiled with `interrupt_before` on this node."""
    return {}


def report_generator_node(state: AgentSharedState) -> dict[str, Any]:
    """Placeholder for PDF generation and blacklist registration (TASK-209)."""
    return {}


def audit_log_cancel_node(state: AgentSharedState) -> dict[str, Any]:
    """Placeholder for the append-only cancel audit entry (TASK-208)."""
    return {}


def route_evidence(state: AgentSharedState) -> str:
    """Route OCR-capable evidence to the OCR node, otherwise to verification.

    This is the engine-level skeleton; TASK-202 expands it with metadata and
    extracted-entity based routing.
    """
    mime_types = {item.mime_type.lower() for item in state.evidence_list}
    if any(marker in mime for mime in mime_types for marker in _OCR_MIME_TYPES):
        return EVIDENCE_OCR
    return VERIFICATION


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
    builder.add_edge(CLASSIFICATION_RISK, RESPONSE_MITIGATION)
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
