import hashlib
from datetime import datetime, timezone

import pytest

from physics_review.adapters.persistence_memory import InMemoryReviewRepository
from physics_review.adapters.reporting_jinja import JinjaReportRenderer
from physics_review.application.record_decision import RecordDecision
from physics_review.contracts.common import SourceSpan
from physics_review.contracts.document import (
    DocumentSnapshot,
    FormulaRecord,
    FormulaStyle,
    ImportedDocumentAggregate,
)
from physics_review.contracts.reporting import ReportOptions
from physics_review.contracts.review import ReviewSnapshot


def snapshot() -> ReviewSnapshot:
    raw = r"\(x=1\)"
    formula = FormulaRecord(
        id="EQ-1",
        document_id="DOC-1",
        block_id="BLOCK-1",
        sequence=0,
        style=FormulaStyle.inline,
        span=SourceSpan(
            document_id="DOC-1",
            start_offset=0,
            end_offset=len(raw),
            start_line=1,
            start_column=1,
            end_line=1,
            end_column=len(raw) + 1,
        ),
        latex_raw=raw,
        latex_sha256=hashlib.sha256(raw.encode()).hexdigest(),
    )
    document = DocumentSnapshot(
        id="DOC-1",
        source_name="sample.md",
        encoding="utf-8",
        byte_sha256="a" * 64,
        text_sha256="b" * 64,
        imported_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    return ReviewSnapshot(document=document, formulas=[formula])


def test_json_and_html_reports_are_reproducible_and_use_raw_latex() -> None:
    renderer = JinjaReportRenderer()
    review = snapshot()

    json_first = renderer.render(review, ReportOptions(format="json", locale="zh-CN"))
    json_second = renderer.render(review, ReportOptions(format="json", locale="zh-CN"))
    html = renderer.render(review, ReportOptions(format="html", locale="zh-CN"))

    assert json_first.content_ref == json_second.content_ref
    assert json_first.sha256 == hashlib.sha256(json_first.content_ref.encode()).hexdigest()
    assert r"\(x=1\)" in html.content_ref
    assert "全文无条件正确" in html.content_ref


def test_renderer_rejects_formula_hash_tampering() -> None:
    review = snapshot()
    formula = review.formulas[0].model_copy(update={"latex_raw": r"\(x=2\)"})
    tampered = review.model_copy(update={"formulas": [formula]})

    with pytest.raises(ValueError, match="REPORT_FORMULA_HASH_MISMATCH"):
        JinjaReportRenderer().render(tampered, ReportOptions(format="html", locale="zh-CN"))


def test_decisions_are_appended_and_previous_decision_remains() -> None:
    repository = InMemoryReviewRepository()
    repository.save_import(
        ImportedDocumentAggregate(
            document=snapshot().document,
            formulas=snapshot().formulas,
        )
    )
    recorder = RecordDecision(repository)
    first = recorder.execute(question_id="Q-1", selected_option_ids=["yes"], actor="user")
    second = recorder.execute(
        question_id="Q-1",
        selected_option_ids=["no"],
        actor="user",
        supersedes_decision_id=first.id,
    )

    decisions = repository.get_snapshot("DOC-1").decisions
    assert [item.id for item in decisions] == [first.id, second.id]
    assert decisions[1].supersedes_decision_id == first.id
