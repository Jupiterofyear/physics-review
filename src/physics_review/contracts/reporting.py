from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from physics_review.contracts.common import ContractModel, ensure_aware
from physics_review.contracts.formalization import (
    CandidateValidationReport,
    ConfirmedFormalization,
    FormalizationCandidateSet,
    HumanSemanticDecision,
    ReviewCard,
)
from physics_review.contracts.proof import ProofEvidence, ProofTask


class ReportOptions(ContractModel):
    format: Literal["html", "json"]
    locale: str = Field(min_length=1)
    include_full_evidence: bool = False


class FormalizationReportContext(ContractModel):
    """Candidate-review and proof records that live outside the legacy review snapshot."""

    candidate_set: FormalizationCandidateSet | None = None
    validation_report: CandidateValidationReport | None = None
    review_cards: list[ReviewCard] = Field(default_factory=list)
    semantic_decisions: list[HumanSemanticDecision] = Field(default_factory=list)
    confirmed_formalization: ConfirmedFormalization | None = None
    proof_tasks: list[ProofTask] = Field(default_factory=list)
    proof_evidence: list[ProofEvidence] = Field(default_factory=list)


class ReportArtifact(ContractModel):
    id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    media_type: str = Field(min_length=1)
    content_ref: str
    sha256: str = Field(min_length=64, max_length=64)
    generated_at: datetime

    _aware_generated_at = field_validator("generated_at")(ensure_aware)
