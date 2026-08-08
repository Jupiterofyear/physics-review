import sqlite3

import pytest

from physics_review.adapters.persistence_sqlite import SqliteReviewRepository
from physics_review.contracts.document import DocumentSnapshot, ImportedDocumentAggregate
from physics_review.contracts.review import ReviewGraphAggregate


def document(document_id: str) -> DocumentSnapshot:
    from datetime import datetime, timezone

    return DocumentSnapshot(
        id=document_id,
        source_name=f"{document_id}.md",
        encoding="utf-8",
        byte_sha256="a" * 64,
        text_sha256="b" * 64,
        imported_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )


def test_sqlite_has_forward_schema_migrations(tmp_path) -> None:
    path = tmp_path / "legacy.db"
    connection = sqlite3.connect(path)
    connection.executescript(
        "CREATE TABLE schema_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);"
        "INSERT INTO schema_meta VALUES ('schema_version', '1');"
        "CREATE TABLE backend_evidence(evidence_id TEXT PRIMARY KEY, "
        "obligation_id TEXT NOT NULL, payload TEXT NOT NULL);"
        "CREATE TABLE human_decisions(decision_id TEXT PRIMARY KEY, "
        "question_id TEXT NOT NULL, payload TEXT NOT NULL);"
    )
    connection.commit()
    connection.close()

    SqliteReviewRepository(path)
    connection = sqlite3.connect(path)
    assert (
        connection.execute("SELECT value FROM schema_meta WHERE key='schema_version'").fetchone()[0]
        == "3"
    )
    assert "document_id" in {
        row[1] for row in connection.execute("PRAGMA table_info(backend_evidence)")
    }
    assert connection.execute(
        "SELECT 1 FROM sqlite_master WHERE name='review_submissions'"
    ).fetchone()
    connection.close()


def test_review_submission_is_atomic(tmp_path) -> None:
    repository = SqliteReviewRepository(tmp_path / "review.db")
    repository.save_import(ImportedDocumentAggregate(document=document("DOC-1")))
    graph = ReviewGraphAggregate(document_id="DOC-1")
    from datetime import datetime, timezone

    from physics_review.contracts.review import BackendEvidence, BackendIdentity, BackendResult

    evidence = BackendEvidence(
        id="E-1",
        obligation_id="OB-1",
        document_id="DOC-2",
        backend=BackendIdentity(name="test", version="1", adapter_version="1"),
        result=BackendResult.unknown,
        normalized_input="x",
        duration_ms=0,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    with pytest.raises(ValueError, match="STORE_EVIDENCE_DOCUMENT_MISMATCH"):
        repository.save_review_submission("DOC-1", graph, [], [evidence], [], [])
    snapshot = repository.get_snapshot("DOC-1")
    assert snapshot.derivations == []
    assert snapshot.evidence == []


def test_web_import_rejects_large_request_and_invalid_base64(tmp_path) -> None:
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from physics_review.bootstrap import create_runtime
    from physics_review.delivery.api import create_app

    client = TestClient(create_app(create_runtime(tmp_path / "review.db")))
    invalid = client.post(
        "/documents/import",
        json={"source_name": "sample.md", "content_base64": "%%%"},
    )
    assert invalid.status_code == 400
    assert "INGEST_INVALID_BASE64" in invalid.json()["detail"]
    large = client.post("/documents/import", content=b"x" * (8 * 1024 * 1024 + 1))
    assert large.status_code == 413


def test_web_page_and_dependency_free_multipart_fallback(tmp_path, monkeypatch) -> None:
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    import physics_review.delivery.api.app as api_module
    from physics_review.bootstrap import create_runtime
    from physics_review.delivery.api import create_app

    original_find_spec = api_module.importlib.util.find_spec

    def find_spec(name: str, *args, **kwargs):
        if name == "multipart":
            return None
        return original_find_spec(name, *args, **kwargs)

    monkeypatch.setattr(api_module.importlib.util, "find_spec", find_spec)
    client = TestClient(create_app(create_runtime(tmp_path / "review.db")))

    page = client.get("/")
    assert page.status_code == 200
    assert "graph-editor" in page.text
    assert "MathJax" not in page.text

    imported = client.post(
        "/documents/import",
        files={"file": ("示例.md", b"$x=1$", "text/markdown")},
    )
    assert imported.status_code == 200
    assert imported.json()["formula_count"] == 1
    snapshot = client.get(f"/documents/{imported.json()['document_id']}")
    assert snapshot.json()["document"]["source_name"] == "示例.md"
