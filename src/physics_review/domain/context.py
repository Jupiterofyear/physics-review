from dataclasses import dataclass

from physics_review.contracts.common import SourceSpan
from physics_review.contracts.context import (
    ContextDiagnostic,
    EffectiveContext,
    ScopedSymbolDeclaration,
    ScopeKind,
)
from physics_review.contracts.math import SymbolDeclaration


@dataclass(frozen=True)
class _Scope:
    kind: ScopeKind
    parent_ref: str | None


class SymbolContext:
    def __init__(self) -> None:
        self._scopes: dict[str, _Scope] = {}
        self._declarations: dict[str, list[ScopedSymbolDeclaration]] = {}

    def register_scope(
        self,
        scope_ref: str,
        kind: ScopeKind,
        parent_ref: str | None = None,
    ) -> None:
        if scope_ref in self._scopes:
            current = self._scopes[scope_ref]
            if current != _Scope(kind=kind, parent_ref=parent_ref):
                raise ValueError(
                    f"scope already registered with different parent or kind: {scope_ref}"
                )
            return
        if parent_ref is not None and parent_ref not in self._scopes:
            raise KeyError(f"unknown parent scope: {parent_ref}")
        if parent_ref == scope_ref:
            raise ValueError("scope cannot be its own parent")
        self._scopes[scope_ref] = _Scope(kind=kind, parent_ref=parent_ref)

    def declare(
        self,
        scope_ref: str,
        declaration: SymbolDeclaration,
        source_span: SourceSpan | None = None,
    ) -> list[ContextDiagnostic]:
        if scope_ref not in self._scopes:
            raise KeyError(f"unknown scope: {scope_ref}")
        scoped = ScopedSymbolDeclaration(
            scope_kind=self._scopes[scope_ref].kind,
            scope_ref=scope_ref,
            declaration=declaration,
            source_span=source_span,
        )
        existing = self._declarations.setdefault(declaration.name, [])
        diagnostics: list[ContextDiagnostic] = []
        for prior in existing:
            if prior.scope_ref == scope_ref:
                if prior.declaration != declaration:
                    diagnostics.append(self._conflict(declaration.name, prior.scope_ref, scope_ref))
                continue
            if self._related(scope_ref, prior.scope_ref) and prior.declaration != declaration:
                diagnostics.append(self._conflict(declaration.name, prior.scope_ref, scope_ref))
        existing.append(scoped)
        return diagnostics

    def effective(self, scope_ref: str) -> EffectiveContext:
        chain = self._scope_chain(scope_ref)
        selected: dict[str, ScopedSymbolDeclaration] = {}
        diagnostics: list[ContextDiagnostic] = []
        for current_ref in chain:
            for name, declarations in self._declarations.items():
                for declaration in declarations:
                    if declaration.scope_ref != current_ref:
                        continue
                    prior = selected.get(name)
                    if prior is not None and prior.declaration != declaration.declaration:
                        diagnostics.append(self._conflict(name, prior.scope_ref, current_ref))
                    selected[name] = declaration
        return EffectiveContext(
            scope_ref=scope_ref,
            declarations=list(selected.values()),
            diagnostics=self._deduplicate_diagnostics(diagnostics),
        )

    def _scope_chain(self, scope_ref: str) -> list[str]:
        if scope_ref not in self._scopes:
            raise KeyError(f"unknown scope: {scope_ref}")
        chain: list[str] = []
        current: str | None = scope_ref
        while current is not None:
            if current in chain:
                raise ValueError(f"scope cycle detected at: {current}")
            chain.append(current)
            current = self._scopes[current].parent_ref
        chain.reverse()
        return chain

    def _related(self, left: str, right: str) -> bool:
        return left in self._scope_chain(right) or right in self._scope_chain(left)

    @staticmethod
    def _conflict(name: str, first_scope: str, second_scope: str) -> ContextDiagnostic:
        return ContextDiagnostic(
            code="CONTEXT_SYMBOL_CONFLICT",
            message=f"symbol {name!r} has incompatible declarations",
            symbol_name=name,
            scope_refs=[first_scope, second_scope],
        )

    @staticmethod
    def _deduplicate_diagnostics(
        diagnostics: list[ContextDiagnostic],
    ) -> list[ContextDiagnostic]:
        result: list[ContextDiagnostic] = []
        seen: set[tuple[str, str, tuple[str, ...]]] = set()
        for diagnostic in diagnostics:
            key = (diagnostic.code, diagnostic.symbol_name, tuple(diagnostic.scope_refs))
            if key not in seen:
                seen.add(key)
                result.append(diagnostic)
        return result
