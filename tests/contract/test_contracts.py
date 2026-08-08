from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from physics_review.contracts import (
    DocumentSnapshot,
    ReviewState,
    ReviewStatus,
    SourceSpan,
)


def test_contracts_are_json_serializable_and_versioned() -> None:
    span = SourceSpan(
        document_id="DOC-1",
        start_offset=0,
        end_offset=3,
        start_line=1,
        start_column=1,
        end_line=1,
        end_column=4,
    )
    state = ReviewState(
        fidelity=ReviewStatus.unverified,
        mathematical=ReviewStatus.unverified,
        physical=ReviewStatus.unverified,
    )

    assert span.model_dump()["schema_version"] == "1.0"
    assert '"schema_version":"1.0"' in state.model_dump_json()


def test_source_span_rejects_invalid_order() -> None:
    with pytest.raises(ValidationError):
        SourceSpan(
            document_id="DOC-1",
            start_offset=4,
            end_offset=3,
            start_line=1,
            start_column=5,
            end_line=1,
            end_column=4,
        )


def test_timestamps_require_timezone() -> None:
    with pytest.raises(ValidationError):
        DocumentSnapshot(
            id="DOC-1",
            source_name="example.md",
            encoding="utf-8",
            byte_sha256="a" * 64,
            text_sha256="b" * 64,
            imported_at=datetime(2026, 1, 1),
        )

    snapshot = DocumentSnapshot(
        id="DOC-1",
        source_name="example.md",
        encoding="utf-8",
        byte_sha256="a" * 64,
        text_sha256="b" * 64,
        imported_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    assert snapshot.imported_at.tzinfo is not None
