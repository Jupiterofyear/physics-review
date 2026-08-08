from typing import Literal

from pydantic import Field

from physics_review.contracts.common import ContractModel, ReviewStatus, SourceSpan


class ParseDiagnostic(ContractModel):
    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    span: SourceSpan | None = None
    severity: Literal["info", "warning", "error"]


class SymbolDeclaration(ContractModel):
    name: str = Field(min_length=1)
    mathematical_type: str | None = None
    domain: str | None = None
    unit: str | None = None


class ParsedExpression(ContractModel):
    formula_id: str = Field(min_length=1)
    expression_language: Literal["srepr-v1"] = "srepr-v1"
    expression_text: str | None = None
    free_symbols: list[str] = Field(default_factory=list)
    declarations: list[SymbolDeclaration] = Field(default_factory=list)
    status: ReviewStatus
    diagnostics: list[ParseDiagnostic] = Field(default_factory=list)
    source_span: SourceSpan | None = None
