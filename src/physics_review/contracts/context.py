from pydantic import Field

from physics_review.contracts.common import ContractModel, SourceSpan
from physics_review.contracts.conditions import ScopeKind
from physics_review.contracts.math import SymbolDeclaration


class ScopedSymbolDeclaration(ContractModel):
    scope_kind: ScopeKind
    scope_ref: str = Field(min_length=1)
    declaration: SymbolDeclaration
    source_span: SourceSpan | None = None


class ContextDiagnostic(ContractModel):
    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    symbol_name: str = Field(min_length=1)
    scope_refs: list[str] = Field(default_factory=list)


class EffectiveContext(ContractModel):
    scope_ref: str = Field(min_length=1)
    declarations: list[ScopedSymbolDeclaration] = Field(default_factory=list)
    diagnostics: list[ContextDiagnostic] = Field(default_factory=list)
