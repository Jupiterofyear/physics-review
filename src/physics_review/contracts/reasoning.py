from enum import StrEnum

from pydantic import Field

from physics_review.contracts.common import ContractModel, ReviewState, SourceSpan
from physics_review.contracts.verification import DimensionalEvidence


class DerivationKind(StrEnum):
    derivation = "derivation"
    cases = "cases"
    parallel_models = "parallel-models"
    model_refinement = "model-refinement"
    lemma = "lemma"


class Derivation(ContractModel):
    id: str = Field(min_length=1)
    kind: DerivationKind
    source_span: SourceSpan
    premise_refs: list[str] = Field(default_factory=list)
    condition_refs: list[str] = Field(default_factory=list)
    conclusion_ref: str = Field(min_length=1)
    branch_refs: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    state: ReviewState


class GraphIssue(ContractModel):
    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    object_refs: list[str] = Field(default_factory=list)
    severity: str


class GraphReport(ContractModel):
    valid: bool
    issues: list[GraphIssue] = Field(default_factory=list)
    topological_order: list[str] = Field(default_factory=list)


class StatusReason(ContractModel):
    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    blocking_refs: list[str] = Field(default_factory=list)


class StatusEvaluationRequest(ContractModel):
    object_id: str = Field(min_length=1)
    current_state: ReviewState
    prerequisite_states: dict[str, ReviewState] = Field(default_factory=dict)
    evidence: list[object] = Field(default_factory=list)
    active_condition_ids: list[str] = Field(default_factory=list)
    dimensional_evidence: list[DimensionalEvidence] = Field(default_factory=list)


class StatusEvaluationResult(ContractModel):
    object_id: str = Field(min_length=1)
    state: ReviewState
    reasons: list[StatusReason] = Field(default_factory=list)
