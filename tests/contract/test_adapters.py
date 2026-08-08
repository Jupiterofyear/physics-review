from datetime import datetime, timezone

from physics_review.adapters.ai_disabled import DisabledCandidateProvider
from physics_review.adapters.persistence_memory import InMemoryReviewRepository
from physics_review.contracts.document import DocumentSnapshot


class ImportedDocument:
    def __init__(self, document):
        self.document = document
        self.blocks = []
        self.formulas = []


def test_disabled_ai_is_safe_default() -> None:
    assert DisabledCandidateProvider().propose(object()) == []


def test_memory_repository_returns_a_snapshot() -> None:
    document = DocumentSnapshot(
        id="DOC-1",
        source_name="example.md",
        encoding="utf-8",
        byte_sha256="a" * 64,
        text_sha256="b" * 64,
        imported_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    repository = InMemoryReviewRepository()
    repository.save_import(ImportedDocument(document))

    snapshot = repository.get_snapshot("DOC-1")

    assert snapshot.document.id == "DOC-1"
    assert snapshot.schema_version == "1.0"
