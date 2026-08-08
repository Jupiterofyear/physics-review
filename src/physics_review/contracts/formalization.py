from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator

from physics_review.contracts.common import VersionedContractModel, ensure_aware
from physics_review.contracts.source import SourceIndex


class LogicBlockKind(StrEnum):
    linear = "linear"
    branching = "branching"
    parallel = "parallel"
    contradiction = "contradiction"
    lemma = "lemma"
    equivalence = "equivalence"
    model_replacement = "model-replacement"
    approximation = "approximation"
    numeric_estimate = "numeric-estimate"


def _all_logic_block_kinds() -> list[LogicBlockKind]:
    return [kind for kind in LogicBlockKind]


class FormalizationRequest(VersionedContractModel):
    document_id: str = Field(min_length=1)
    source_index_version: str = Field(min_length=1)
    source_name: str = Field(min_length=1)
    normalized_text: str
    source_objects: list[dict[str, Any]] = Field(default_factory=list)
    formula_registry: list[dict[str, Any]] = Field(default_factory=list)
    prompt_version: str = Field(min_length=1)
    ir_version: Literal["logic-ir-v1", "math-ir-v2"] = "math-ir-v2"
    requested_logic_kinds: list[LogicBlockKind] = Field(default_factory=_all_logic_block_kinds)
    diagnostic_feedback: list[dict[str, str]] = Field(default_factory=list)


class FormalizationOptions(VersionedContractModel):
    prompt_version: str = "formalization-v2"


class ConditionKind(StrEnum):
    domain = "domain"
    mathematical = "mathematical"
    physical = "physical"
    model = "model"
    approximation = "approximation"
    unit = "unit"
    convention = "convention"


class ConditionOrigin(StrEnum):
    explicit_text = "explicit-text"
    implicit_required = "implicit-required"
    mechanical_derived = "mechanical-derived"


class MechanicalDiagnostic(VersionedContractModel):
    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    path: str = Field(min_length=1)
    severity: Literal["error", "warning"] = "error"
    retryable: bool = True
    details: dict[str, str] = Field(default_factory=dict)


class LogicBlockCandidate(VersionedContractModel):
    logic_block_id: str = Field(min_length=1)
    kind: LogicBlockKind
    source_object_ids: list[str] = Field(min_length=1)
    premise_formula_ids: list[str] = Field(default_factory=list)
    conclusion_formula_ids: list[str] = Field(default_factory=list)
    condition_ids: list[str] = Field(default_factory=list)
    child_logic_block_ids: list[str] = Field(default_factory=list)
    referenced_logic_block_ids: list[str] = Field(default_factory=list)
    formal_proposition_ids: list[str] = Field(default_factory=list)
    mutually_exclusive: bool = False
    confidence: float | None = Field(default=None, ge=0, le=1)
    ambiguities: list[str] = Field(default_factory=list)


class SymbolInterpretationCandidate(VersionedContractModel):
    symbol_id: str = Field(min_length=1)
    surface_name: str = Field(min_length=1)
    source_object_ids: list[str] = Field(min_length=1)
    meaning: str = Field(min_length=1)
    formal_name: str = Field(min_length=1)
    sort: str = Field(min_length=1)
    domain: str = Field(min_length=1)
    type_ir: dict[str, Any] | str | None = None
    quantifier: Literal["forall", "exists", "fixed", "unknown"]
    unit: str | None = None
    dimension_ir: dict[str, Any] | None = None
    scope_logic_block_id: str = Field(min_length=1)
    ambiguities: list[str] = Field(default_factory=list)


class ConditionCandidate(VersionedContractModel):
    condition_id: str = Field(min_length=1)
    kind: ConditionKind
    source_object_ids: list[str] = Field(min_length=1)
    statement: str = Field(min_length=1)
    formal_expression: str = Field(min_length=1)
    formal_language: str = Field(min_length=1)
    predicate_ir: dict[str, Any] | None = None
    scope_logic_block_id: str = Field(min_length=1)
    required_by_ids: list[str] = Field(default_factory=list)
    origin: ConditionOrigin
    confidence: float | None = Field(default=None, ge=0, le=1)
    ambiguities: list[str] = Field(default_factory=list)


class BranchCaseCandidate(VersionedContractModel):
    """Explicit mapping from a case condition to its case conclusion."""

    branch_id: str = Field(min_length=1)
    condition_expression_id: str = Field(min_length=1)
    conclusion_expression_id: str | None = None


class FormalPropositionCandidate(VersionedContractModel):
    proposition_id: str = Field(min_length=1)
    logic_block_id: str = Field(min_length=1)
    quantified_symbol_ids: list[str] = Field(default_factory=list)
    assumption_refs: list[str] = Field(default_factory=list)
    premise_formula_ids: list[str] = Field(default_factory=list)
    conclusion_formula_ids: list[str] = Field(default_factory=list)
    relation_kind: str = Field(min_length=1)
    formal_ir: dict[str, Any] | str
    source_object_ids: list[str] = Field(min_length=1)
    branch_cases: list[BranchCaseCandidate] = Field(default_factory=list)


class MathExpressionCandidate(VersionedContractModel):
    expression_id: str = Field(min_length=1)
    source_formula_ids: list[str] = Field(default_factory=list)
    source_object_ids: list[str] = Field(min_length=1)
    role: Literal["term", "predicate"]
    math_ir: dict[str, Any]
    symbol_refs: list[str] = Field(default_factory=list)
    inferred_type: dict[str, Any] | str | None = None
    inferred_dimension: dict[str, Any] | None = None
    ambiguities: list[str] = Field(default_factory=list)


class FormalizationCandidateSet(VersionedContractModel):
    candidate_set_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    source_index_version: str = Field(min_length=1)
    ir_version: Literal["logic-ir-v1", "math-ir-v2"]
    prompt_version: str = Field(min_length=1)
    provider: str = Field(min_length=1)
    model: str = Field(min_length=1)
    logic_blocks: list[LogicBlockCandidate] = Field(default_factory=list)
    symbol_interpretations: list[SymbolInterpretationCandidate] = Field(default_factory=list)
    math_expressions: list[MathExpressionCandidate] = Field(default_factory=list)
    conditions: list[ConditionCandidate] = Field(default_factory=list)
    formal_propositions: list[FormalPropositionCandidate] = Field(default_factory=list)
    diagnostics: list[MechanicalDiagnostic] = Field(default_factory=list)
    raw_response_ref: str | None = None

    @property
    def content_hash(self) -> str:
        from physics_review.domain.versioning import content_hash

        return content_hash(self.model_dump(mode="json"), prefix="CAND-")


class DerivedDependencyEdge(VersionedContractModel):
    source_id: str = Field(min_length=1)
    target_id: str = Field(min_length=1)
    relation: Literal["premise", "condition", "child", "reference"]


class DerivedDependencyGraph(VersionedContractModel):
    nodes: list[str] = Field(default_factory=list)
    edges: list[DerivedDependencyEdge] = Field(default_factory=list)
    topological_order: list[str] = Field(default_factory=list)


class CandidateValidationReport(VersionedContractModel):
    candidate_set_id: str = Field(min_length=1)
    valid: bool
    errors: list[MechanicalDiagnostic] = Field(default_factory=list)
    warnings: list[MechanicalDiagnostic] = Field(default_factory=list)
    derived_dependency_graph: DerivedDependencyGraph
    normalized_formal_ir_hashes: dict[str, str] = Field(default_factory=dict)
    normalized_math_ir_hashes: dict[str, str] = Field(default_factory=dict)
    inferred_types: dict[str, str] = Field(default_factory=dict)
    inferred_dimensions: dict[str, dict[str, Any]] = Field(default_factory=dict)
    well_definedness_obligations: list[dict[str, Any]] = Field(default_factory=list)


class ReadonlySourceExcerpt(VersionedContractModel):
    object_id: str = Field(min_length=1)
    kind: str = Field(min_length=1)
    text: str
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=0)
    sha256: str = Field(min_length=64, max_length=64)


class ReadonlyFormulaRef(VersionedContractModel):
    formula_id: str = Field(min_length=1)
    latex_raw: str
    latex_sha256: str = Field(min_length=64, max_length=64)
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=0)


class ReviewCard(VersionedContractModel):
    review_card_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    candidate_set_id: str = Field(min_length=1)
    logic_block_id: str = Field(min_length=1)
    candidate_content_hash: str = Field(min_length=1)
    readonly_source_excerpts: list[ReadonlySourceExcerpt] = Field(default_factory=list)
    readonly_formula_refs: list[ReadonlyFormulaRef] = Field(default_factory=list)
    ai_logic_interpretation: LogicBlockCandidate
    ai_symbol_interpretations: list[SymbolInterpretationCandidate] = Field(default_factory=list)
    ai_math_expressions: list[MathExpressionCandidate] = Field(default_factory=list)
    ai_conditions: list[ConditionCandidate] = Field(default_factory=list)
    ai_formal_propositions: list[FormalPropositionCandidate] = Field(default_factory=list)
    mechanical_diagnostics: list[MechanicalDiagnostic] = Field(default_factory=list)


class SemanticDecisionAction(StrEnum):
    accept = "accept"
    accept_with_patch = "accept-with-patch"
    choose_alternative = "choose-alternative"
    reject_for_retranslation = "reject-for-retranslation"


class SemanticDecisionInput(VersionedContractModel):
    decision_id: str | None = None
    review_card_id: str = Field(min_length=1)
    candidate_content_hash: str = Field(min_length=1)
    action: SemanticDecisionAction
    patch: dict[str, Any] = Field(default_factory=dict)
    actor: str = Field(min_length=1)
    supersedes_decision_id: str | None = None


class HumanSemanticDecision(VersionedContractModel):
    decision_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    review_card_id: str = Field(min_length=1)
    candidate_content_hash: str = Field(min_length=1)
    action: SemanticDecisionAction
    patch: dict[str, Any] = Field(default_factory=dict)
    actor: str = Field(min_length=1)
    decided_at: datetime
    supersedes_decision_id: str | None = None

    _aware_decided_at = field_validator("decided_at")(ensure_aware)

    @model_validator(mode="after")
    def validate_patch_scope(self):
        forbidden = {
            "document_id",
            "source_name",
            "encoding",
            "raw_byte_sha256",
            "normalized_text_sha256",
            "normalized_text",
            "source_index_version",
            "source_snapshot",
            "source_index",
            "source_objects",
            "source_object_id",
            "raw_text",
            "raw_sha256",
            "span",
            "sequence",
            "parent_object_id",
            "formula_records",
            "formulas",
            "formula_id",
            "block_id",
            "style",
            "delimiter_kind",
            "explicit_label",
            "latex_raw",
            "formula_text",
            "formula_sha256",
            "proof_status",
            "status",
            "anchor_position",
        }

        def find_illegal(value: Any) -> set[str]:
            found: set[str] = set()
            if isinstance(value, dict):
                for key, child in value.items():
                    if key in forbidden:
                        found.add(key)
                    found.update(find_illegal(child))
            elif isinstance(value, list):
                for child in value:
                    found.update(find_illegal(child))
            return found

        illegal = find_illegal(self.patch)
        if illegal:
            raise ValueError("SEMANTIC_PATCH_PROGRAM_FIELDS: " + ", ".join(sorted(illegal)))
        if self.action == SemanticDecisionAction.accept and self.patch:
            raise ValueError("SEMANTIC_ACCEPT_PATCH_NOT_EMPTY")
        if self.action == SemanticDecisionAction.accept_with_patch and not self.patch:
            raise ValueError("SEMANTIC_PATCH_REQUIRED")
        return self


class ConfirmedFormalization(VersionedContractModel):
    formalization_version_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    source_index_version: str = Field(min_length=1)
    ir_version: Literal["logic-ir-v1", "math-ir-v2"]
    confirmed_logic_blocks: list[LogicBlockCandidate] = Field(default_factory=list)
    confirmed_symbols: list[SymbolInterpretationCandidate] = Field(default_factory=list)
    confirmed_expressions: list[MathExpressionCandidate] = Field(default_factory=list)
    confirmed_conditions: list[ConditionCandidate] = Field(default_factory=list)
    confirmed_propositions: list[FormalPropositionCandidate] = Field(default_factory=list)
    decision_ids: list[str] = Field(default_factory=list)
    canonical_sha256: str = Field(min_length=64, max_length=64)

    @property
    def content_hash(self) -> str:
        return self.canonical_sha256


def candidate_set_from_source_index(
    candidate: FormalizationCandidateSet,
    source_index: SourceIndex,
) -> FormalizationCandidateSet:
    if candidate.document_id != source_index.document_id:
        raise ValueError("AI_DOCUMENT_MISMATCH")
    if candidate.source_index_version != source_index.source_index_version:
        raise ValueError("AI_SOURCE_INDEX_VERSION_MISMATCH")
    return candidate
