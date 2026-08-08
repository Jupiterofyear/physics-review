from datetime import datetime, timezone
from enum import StrEnum

from pydantic import Field, field_validator

from physics_review.contracts.common import ContractModel, ensure_aware
from physics_review.contracts.math import ParseDiagnostic, SymbolDeclaration


class ObligationKind(StrEnum):
    equality = "equality"
    implication = "implication"
    derivative = "derivative"
    antiderivative = "antiderivative"
    substitution = "substitution"
    numeric_recalculation = "numeric-recalculation"
    domain = "domain"
    dimensional = "dimensional"
    branch_coverage = "branch-coverage"
    branch_exclusivity = "branch-exclusivity"


class MathObligation(ContractModel):
    id: str = Field(min_length=1)
    document_id: str | None = Field(default=None, min_length=1)
    kind: ObligationKind
    premise_expressions: list[str] = Field(default_factory=list)
    conclusion_expression: str = Field(min_length=1)
    assumption_expressions: list[str] = Field(default_factory=list)
    symbol_declarations: list[SymbolDeclaration] = Field(default_factory=list)
    source_refs: list[str] = Field(default_factory=list)
    timeout_seconds: int = Field(ge=1)
    dimensional_expression: str | None = None


class DimensionalStatus(StrEnum):
    consistent = "consistent"
    inconsistent = "inconsistent"
    incomplete = "incomplete"
    unknown = "unknown"


class DimensionalEvidence(ContractModel):
    id: str = Field(min_length=1)
    expression_ref: str = Field(min_length=1)
    status: DimensionalStatus
    normalized_input: str
    left_dimension: str | None = None
    right_dimension: str | None = None
    diagnostics: list[ParseDiagnostic] = Field(default_factory=list)
    document_id: str | None = Field(default=None, min_length=1)
    obligation_id: str | None = Field(default=None, min_length=1)
    backend_name: str = "pint"
    backend_version: str = "unknown"
    adapter_version: str = "0.1.0"
    duration_ms: int = Field(default=0, ge=0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    _aware_created_at = field_validator("created_at")(ensure_aware)
