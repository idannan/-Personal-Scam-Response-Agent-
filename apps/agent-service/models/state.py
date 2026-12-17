"""Typed shared state exchanged between LangGraph agents (TASK-106).

Field names and defaults follow specs/03-SDD.md section 3.1. Additional
bounds, enums and the version field follow specs/01-PRD.md section 5.2,
specs/02-SRS.md sections 6.2 and 6.3, and the CHECK constraints created
by TASK-104. No framework, LLM or database dependency is imported here;
this module is a pure Pydantic contract.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Actions that produce an official artefact or touch the community
# blacklist must never bypass human approval (BR-04, FSD).
APPROVAL_REQUIRED_ACTIONS = frozenset(
    {
        "GENERATE_REPORT",
        "GENERATE_REPORT_AND_BLACKLIST",
        "COMMUNITY_BLACKLIST",
    }
)


class StrictModel(BaseModel):
    """Reject unknown keys so agent typos fail fast instead of losing data."""

    model_config = ConfigDict(extra="forbid")


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    UNDETERMINED = "UNDETERMINED"


class ApprovalStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    MODIFIED = "MODIFIED"


class RoutingDecision(str, Enum):
    EVIDENCE_OCR = "evidence_ocr"
    VERIFICATION = "verification"


class ExtractedEntities(StrictModel):
    bank_accounts: list[str] = Field(default_factory=list)
    phone_numbers: list[str] = Field(default_factory=list)
    urls: list[str] = Field(default_factory=list)
    # TASK-204 — additive extension: account-holder/contact or bank name.
    names: list[str] = Field(default_factory=list)
    raw_text: str = ""


class VerificationResult(StrictModel):
    source: str
    entity: str
    is_blacklisted: bool
    threat_score: float = Field(ge=0.0, le=1.0)
    details: dict[str, Any] = Field(default_factory=dict)


class RiskAssessmentState(StrictModel):
    score: int = Field(default=0, ge=0, le=100)
    level: RiskLevel = RiskLevel.UNDETERMINED
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    indicators: list[str] = Field(default_factory=list)
    summary: str = ""


class ProposedAction(StrictModel):
    action_id: str
    action_type: str
    payload: dict[str, Any]
    requires_approval: bool = True

    @model_validator(mode="after")
    def risky_actions_require_approval(self) -> ProposedAction:
        if self.action_type in APPROVAL_REQUIRED_ACTIONS and not self.requires_approval:
            raise ValueError(f"{self.action_type} cannot bypass human approval (BR-04)")
        return self


class EvidenceItem(StrictModel):
    """PRD:180-184 — evidence reference produced by the upload endpoint."""

    file_path: str
    sha256: str = Field(min_length=64, max_length=64)
    mime_type: str


class Classification(StrictModel):
    """PRD:197-200 — classifier output consumed by the risk agent."""

    category: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class AgentSharedState(StrictModel):
    """Central state object managed by LangGraph (SRS:321).

    Agents receive a snapshot of this object and return a partial dict;
    :meth:`apply_update` validates and applies such a patch to a new
    instance so callers never observe a half-mutated state (SRS:331).
    """

    report_id: str
    user_id: str
    # SDD:202 — LangGraph thread key; filled by the API layer before invoke.
    thread_id: str = ""
    version: str = "v1.0"
    # SDD:204 calls this `evidences`; PRD:180 calls it `evidence_list`.
    evidence_list: list[EvidenceItem] = Field(default_factory=list)
    extracted_entities: ExtractedEntities = Field(default_factory=ExtractedEntities)
    verification_results: list[VerificationResult] = Field(default_factory=list)
    classification: Classification = Field(default_factory=Classification)
    risk_assessment: RiskAssessmentState = Field(default_factory=RiskAssessmentState)
    proposed_actions: list[ProposedAction] = Field(default_factory=list)
    approval_status: ApprovalStatus = ApprovalStatus.PENDING
    # TASK-202 — orchestrator decision persisted for SSE/audit (FSD:89-99).
    routing_decision: RoutingDecision = RoutingDecision.VERIFICATION
    routing_reason: str = ""
    conflict_resolved: bool = False
    conflict_note: str | None = None
    # SDD:211-212 — terminal artefacts and failure trail.
    pdf_report_url: str | None = None
    # TASK-209 — checksum of the generated PDF (SRS:299).
    pdf_checksum: str | None = None
    error_log: list[str] = Field(default_factory=list)

    @field_validator("version")
    @classmethod
    def version_format(cls, value: str) -> str:
        parts = value[1:].split(".") if value.startswith("v") else []
        if len(parts) != 2 or not all(part.isdigit() for part in parts):
            raise ValueError("version must have the form vX.Y (e.g. v1.1)")
        return value

    def apply_update(self, patch: dict[str, Any]) -> AgentSharedState:
        """Return a new, fully validated state merged with an agent patch."""
        if not isinstance(patch, dict):
            raise TypeError("agent patch must be a dictionary")
        return self.model_validate({**self.model_dump(), **patch})
