from enum import StrEnum
from typing import Literal

from pydantic import Field

from physics_review.contracts.common import ContractModel, ReviewStatus, SourceSpan


class ConditionKind(StrEnum):
    mathematical = "mathematical"
    physical = "physical"
    model = "model"
    approximation = "approximation"
    unit = "unit"


class ScopeKind(StrEnum):
    context = "context"
    document = "document"
    section = "section"
    branch = "branch"
    step = "step"


class Condition(ContractModel):
    id: str = Field(min_length=1)
    statement: str = Field(min_length=1)
    formal_expression: str | None = None
    formal_language: str | None = None
    kind: ConditionKind
    scope_kind: ScopeKind
    scope_ref: str = Field(min_length=1)
    source_span: SourceSpan | None = None
    supports: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    status: ReviewStatus


class ApproximationSpecification(ContractModel):
    condition_id: str = Field(min_length=1)
    exact_expression: str = Field(min_length=1)
    approximate_expression: str = Field(min_length=1)
    error_measure: Literal["absolute", "relative", "scaled"]
    scale_expression: str | None = None
    tolerance_expression: str = Field(min_length=1)
    parameter_region: list[str] = Field(default_factory=list)


class ApproximationValidation(ContractModel):
    condition_id: str = Field(min_length=1)
    status: ReviewStatus
    diagnostics: list[str] = Field(default_factory=list)
