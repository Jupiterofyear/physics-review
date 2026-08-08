import base64
import hashlib
import json
from pathlib import Path

from physics_review.adapters.formula_scanner import MarkdownFormulaScanner
from physics_review.adapters.ingest_markdown import Base64MarkdownReader, MarkdownBlockParser
from physics_review.adapters.persistence_memory import InMemoryReviewRepository
from physics_review.adapters.reporting_jinja import JinjaReportRenderer
from physics_review.contracts.document import DocumentSource
from physics_review.contracts.reporting import ReportOptions


def test_three_golden_reviews_have_stable_formula_slices_and_reports() -> None:
    root = Path(__file__).parents[2]
    golden = {
        item["source_sha256"]: item
        for item in (
            json.loads(path.read_text(encoding="utf-8"))
            for path in (root / "golden_reviews").glob("*.json")
        )
    }
    reader = Base64MarkdownReader()
    parser = MarkdownBlockParser()
    scanner = MarkdownFormulaScanner()
    renderer = JinjaReportRenderer()
    assert len(golden) == 3
    for source in sorted((root / "例子").glob("*.md")):
        raw_bytes = source.read_bytes()
        source_hash = hashlib.sha256(raw_bytes).hexdigest()
        assert source_hash in golden
        document = reader.read(
            DocumentSource(
                source_name=source.name, content_base64=base64.b64encode(raw_bytes).decode("ascii")
            )
        )
        blocks = parser.parse(document)
        formulas = scanner.extract(document, blocks)
        assert formulas
        first_manifest = [
            (
                item.latex_sha256,
                document.normalized_text[item.span.start_offset : item.span.end_offset],
            )
            for item in formulas
        ]
        second = scanner.extract(document, parser.parse(document))
        assert first_manifest == [
            (
                item.latex_sha256,
                document.normalized_text[item.span.start_offset : item.span.end_offset],
            )
            for item in second
        ]
        assert all(item["human_confirmed"] for item in golden[source_hash]["decisions"])
        assert set(golden[source_hash]["coverage"]) == {"proved", "disproved", "incomplete"}
        repository = InMemoryReviewRepository()
        from physics_review.contracts.document import ImportedDocumentAggregate

        repository.save_import(
            ImportedDocumentAggregate(
                document=document.snapshot.model_copy(
                    update={"normalized_text": document.normalized_text}
                ),
                blocks=blocks,
                formulas=formulas,
            )
        )
        snapshot = repository.get_snapshot(document.snapshot.id)
        html_first = renderer.render(
            snapshot, ReportOptions(format="html", locale="zh-CN")
        ).content_ref
        html_second = renderer.render(
            snapshot, ReportOptions(format="html", locale="zh-CN")
        ).content_ref
        assert html_first == html_second
