from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import Field, field_validator

from physics_review.contracts.common import (
    ContractModel,
    ReviewStatus,
    SourceSpan,
    ensure_aware,
)
from physics_review.contracts.conditions import Condition
from physics_review.contracts.document import (
    DocumentSnapshot,
    FormulaRecord,
    SourceBlock,
)
from physics_review.contracts.math import ParsedExpression, ParseDiagnostic, SymbolDeclaration
from physics_review.contracts.reasoning import Derivation, StatusEvaluationResult
from physics_review.contracts.verification import DimensionalEvidence


class BackendResult(StrEnum):
    proved = "proved"
    disproved = "disproved"
    unknown = "unknown"
    timeout = "timeout"
    error = "error"


class BackendIdentity(ContractModel):
    name: str = Field(min_length=1)
    version: str = Field(min_length=1)
    adapter_version: str = Field(min_length=1)


class ReviewRunMetadata(ContractModel):
    software_version: str = Field(min_length=1)
    generated_at: datetime
    config_summary: dict[str, str] = Field(default_factory=dict)

    _aware_generated_at = field_validator("generated_at")(ensure_aware)


class BackendEvidence(ContractModel):
    id: str = Field(min_length=1)
    obligation_id: str = Field(min_length=1)
    document_id: str | None = Field(default=None, min_length=1)
    backend: BackendIdentity
    result: BackendResult
    normalized_input: str
    raw_output_ref: str | None = None
    raw_output: str | None = None
    generated_condition_expressions: list[str] = Field(default_factory=list)
    counterexample: dict[str, str] | None = None
    source_refs: list[str] = Field(default_factory=list)
    diagnostics: list[ParseDiagnostic] = Field(default_factory=list)
    duration_ms: int = Field(ge=0)
    created_at: datetime

    _aware_created_at = field_validator("created_at")(ensure_aware)


class CandidateKind(StrEnum):
    condition = "condition"
    dependency = "dependency"
    structure = "structure"
    ambiguity = "ambiguity"
    missing_effect = "missing-effect"


class Candidate(ContractModel):
    id: str = Field(min_length=1)
    kind: CandidateKind
    source_spans: list[SourceSpan] = Field(min_length=1)
    referenced_object_ids: list[str] = Field(default_factory=list)
    statement: str = Field(min_length=1)
    formal_options: list[str] = Field(default_factory=list)
    affected_object_ids: list[str] = Field(default_factory=list)
    confidence_note: str | None = None
    provider_name: str | None = None
    model_name: str | None = None
    prompt_version: str | None = None
    raw_response_ref: str | None = None
    status: Literal["candidate"] = "candidate"


class SourceExcerpt(ContractModel):
    span: SourceSpan
    text: str


class CandidateRequest(ContractModel):
    document_id: str = Field(min_length=1)
    excerpts: list[SourceExcerpt] = Field(default_factory=list)
    formula_records: list[FormulaRecord] = Field(default_factory=list)
    known_conditions: list[Condition] = Field(default_factory=list)
    known_object_ids: list[str] = Field(default_factory=list)
    requested_kinds: list[CandidateKind] = Field(default_factory=list)
    prompt_version: str = Field(min_length=1)


class DependencyEdge(ContractModel):
    id: str = Field(min_length=1)
    from_ref: str = Field(min_length=1)
    to_ref: str = Field(min_length=1)
    relation: str = Field(min_length=1)
    scope_ref: str = Field(min_length=1)
    source: Literal["mechanical", "verified-candidate", "human"]


class ReviewQuestion(ContractModel):
    id: str = Field(min_length=1)
    kind: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    source_refs: list[str] = Field(default_factory=list)
    option_ids: list[str] = Field(default_factory=list)
    blocking_object_ids: list[str] = Field(default_factory=list)


class HumanDecision(ContractModel):
    id: str = Field(min_length=1)
    question_id: str = Field(min_length=1)
    selected_option_ids: list[str] = Field(default_factory=list)
    free_text: str | None = None
    actor: str = Field(min_length=1)
    decided_at: datetime
    supersedes_decision_id: str | None = None
    object_id: str | None = Field(default=None, min_length=1)
    selected_status: ReviewStatus | None = None
    document_id: str | None = Field(default=None, min_length=1)
    candidate_id: str | None = Field(default=None, min_length=1)
    candidate_action: Literal["accept", "reject"] | None = None

    _aware_decided_at = field_validator("decided_at")(ensure_aware)


class ReviewGraphAggregate(ContractModel):
    document_id: str = Field(min_length=1)
    conditions: list[Condition] = Field(default_factory=list)
    derivations: list[Derivation] = Field(default_factory=list)
    conclusion_ids: list[str] = Field(default_factory=list)
    edges: list[DependencyEdge] = Field(default_factory=list)
    questions: list[ReviewQuestion] = Field(default_factory=list)
    unresolved_issue_ids: list[str] = Field(default_factory=list)
    expressions: list[ParsedExpression] = Field(default_factory=list)
    symbol_declarations: list[SymbolDeclaration] = Field(default_factory=list)
    scope_parents: dict[str, str | None] = Field(default_factory=dict)
    status_results: list[StatusEvaluationResult] = Field(default_factory=list)
    run_metadata: ReviewRunMetadata | None = None


class RecalculateRequest(ContractModel):
    changed_object_ids: list[str] = Field(default_factory=list)


class VerifyRequest(ContractModel):
    force: bool = False


class DecisionRequest(ContractModel):
    document_id: str = Field(min_length=1)
    question_id: str = Field(min_length=1)
    selected_option_ids: list[str] = Field(default_factory=list)
    actor: str = Field(min_length=1)
    free_text: str | None = None
    supersedes_decision_id: str | None = None
    object_id: str | None = Field(default=None, min_length=1)
    selected_status: ReviewStatus | None = None
    candidate_id: str | None = Field(default=None, min_length=1)
    candidate_action: Literal["accept", "reject"] | None = None


class CandidateDecisionRequest(ContractModel):
    document_id: str = Field(min_length=1)
    candidate_id: str = Field(min_length=1)
    action: Literal["accept", "reject"]
    actor: str = Field(min_length=1)
    question_id: str = "candidate-review"
    free_text: str | None = None


class ReviewSnapshot(ContractModel):
    document: DocumentSnapshot
    blocks: list[SourceBlock] = Field(default_factory=list)
    formulas: list[FormulaRecord] = Field(default_factory=list)
    expressions: list[ParsedExpression] = Field(default_factory=list)
    symbol_declarations: list[SymbolDeclaration] = Field(default_factory=list)
    scope_parents: dict[str, str | None] = Field(default_factory=dict)
    conditions: list[Condition] = Field(default_factory=list)
    derivations: list[Derivation] = Field(default_factory=list)
    conclusion_ids: list[str] = Field(default_factory=list)
    edges: list[DependencyEdge] = Field(default_factory=list)
    evidence: list[BackendEvidence] = Field(default_factory=list)
    dimensional_evidence: list[DimensionalEvidence] = Field(default_factory=list)
    questions: list[ReviewQuestion] = Field(default_factory=list)
    decisions: list[HumanDecision] = Field(default_factory=list)
    unresolved_issue_ids: list[str] = Field(default_factory=list)
    candidates: list[Candidate] = Field(default_factory=list)
    status_results: list[StatusEvaluationResult] = Field(default_factory=list)
    run_metadata: ReviewRunMetadata | None = None
