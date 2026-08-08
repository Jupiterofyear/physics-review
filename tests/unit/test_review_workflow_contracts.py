import base64

from physics_review.adapters.formula_scanner import MarkdownFormulaScanner
from physics_review.adapters.ingest_markdown import Base64MarkdownReader, MarkdownBlockParser
from physics_review.application.build_review import BuildReview
from physics_review.application.import_document import ImportDocument
from physics_review.application.review_workflow import VerifyReview
from physics_review.bootstrap import create_runtime
from physics_review.contracts.common import ReviewState, ReviewStatus
from physics_review.contracts.document import DocumentSource
from physics_review.contracts.math import SymbolDeclaration
from physics_review.contracts.reasoning import Derivation, DerivationKind
from physics_review.contracts.review import ReviewGraphAggregate


def test_scope_and_symbol_context_survive_snapshot_round_trip(tmp_path) -> None:
    database = tmp_path / "scope.db"
    runtime = create_runtime(database)
    aggregate = ImportDocument(
        Base64MarkdownReader(),
        MarkdownBlockParser(),
        MarkdownFormulaScanner(),
        runtime.repository,
    ).execute(
        DocumentSource(
            source_name="scope.md",
            content_base64=base64.b64encode(b"$x=1$").decode("ascii"),
        )
    )
    formula = aggregate.formulas[0]
    derivation = Derivation(
        id="STEP-SCOPE-1",
        kind=DerivationKind.derivation,
        source_span=formula.span,
        conclusion_ref=formula.id,
        state=ReviewState(
            fidelity=ReviewStatus.verified,
            mathematical=ReviewStatus.unverified,
            physical=ReviewStatus.unverified,
        ),
    )
    graph = ReviewGraphAggregate(
        document_id=aggregate.document.id,
        derivations=[derivation],
        conclusion_ids=[formula.id],
        symbol_declarations=[SymbolDeclaration(name="x", domain="real", unit="meter")],
        scope_parents={"document": None, "branch-a": "document"},
    )
    BuildReview(runtime.graph, runtime.repository).execute(graph)

    snapshot = create_runtime(database).repository.get_snapshot(aggregate.document.id)
    assert snapshot.symbol_declarations[0].unit == "meter"
    assert snapshot.scope_parents == {"document": None, "branch-a": "document"}


def test_dimension_expression_split_does_not_split_nested_commas() -> None:
    expression = "Equality(Function(Tuple(Symbol('x'), Symbol('y'))), Symbol('z'))"
    assert VerifyReview._dimension_expression(expression) == (
        "Function(Tuple(Symbol('x'), Symbol('y'))) = Symbol('z')"
    )
