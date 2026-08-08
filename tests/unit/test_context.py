import pytest

from physics_review.contracts.context import ScopeKind
from physics_review.contracts.math import SymbolDeclaration
from physics_review.domain.context import SymbolContext


def test_effective_context_only_contains_ancestor_scopes() -> None:
    context = SymbolContext()
    context.register_scope("document", ScopeKind.document)
    context.register_scope("branch-a", ScopeKind.branch, parent_ref="document")
    context.register_scope("branch-b", ScopeKind.branch, parent_ref="document")
    context.register_scope("step-a", ScopeKind.step, parent_ref="branch-a")
    context.declare("document", SymbolDeclaration(name="x", domain="real"))
    context.declare("branch-a", SymbolDeclaration(name="a"))
    context.declare("branch-b", SymbolDeclaration(name="b"))

    assert {item.declaration.name for item in context.effective("step-a").declarations} == {
        "x",
        "a",
    }


def test_incompatible_redefinition_is_reported() -> None:
    context = SymbolContext()
    context.register_scope("document", ScopeKind.document)
    context.register_scope("section", ScopeKind.section, parent_ref="document")
    context.declare("document", SymbolDeclaration(name="x", domain="real"))

    diagnostics = context.declare("section", SymbolDeclaration(name="x", domain="complex"))

    assert diagnostics[0].code == "CONTEXT_SYMBOL_CONFLICT"
    assert context.effective("section").diagnostics[0].symbol_name == "x"


def test_unknown_parent_and_scope_cycle_are_rejected() -> None:
    context = SymbolContext()
    with pytest.raises(KeyError):
        context.register_scope("child", ScopeKind.step, parent_ref="missing")
