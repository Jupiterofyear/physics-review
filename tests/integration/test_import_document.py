import base64

from physics_review.adapters.formula_scanner import MarkdownFormulaScanner
from physics_review.adapters.ingest_markdown import Base64MarkdownReader, MarkdownBlockParser
from physics_review.adapters.persistence_memory import InMemoryReviewRepository
from physics_review.application.import_document import ImportDocument
from physics_review.contracts.document import DocumentSource


def test_import_use_case_persists_immutable_aggregate() -> None:
    source = DocumentSource(
        source_name="sample.md",
        content_base64=base64.b64encode("# 标题\n\n$x=1$\n".encode()).decode(),
    )
    repository = InMemoryReviewRepository()
    use_case = ImportDocument(
        reader=Base64MarkdownReader(),
        block_parser=MarkdownBlockParser(),
        formula_extractor=MarkdownFormulaScanner(),
        repository=repository,
    )

    aggregate = use_case.execute(source)
    snapshot = repository.get_snapshot(aggregate.document.id)

    assert aggregate.document.block_ids == [block.id for block in aggregate.blocks]
    assert len(snapshot.blocks) == 2
    assert snapshot.formulas[0].latex_raw == "$x=1$"
