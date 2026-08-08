import ast
import base64
from pathlib import Path

import pytest

from physics_review.adapters.ingest_markdown import Base64MarkdownReader
from physics_review.contracts.document import DocumentSource


def test_document_source_rejects_paths_and_non_markdown_files() -> None:
    encoded = base64.b64encode(b"$x=1$").decode("ascii")
    with pytest.raises(ValueError, match="INGEST_INVALID_SOURCE_NAME"):
        DocumentSource(source_name="../unsafe.md", content_base64=encoded)
    with pytest.raises(ValueError, match="INGEST_UNSUPPORTED_EXTENSION"):
        DocumentSource(source_name="notes.txt", content_base64=encoded)


def test_reader_rejects_invalid_base64_and_oversized_content() -> None:
    with pytest.raises(ValueError, match="INGEST_INVALID_BASE64"):
        Base64MarkdownReader().read(
            DocumentSource(source_name="sample.md", content_base64="not base64")
        )
    oversized = base64.b64encode(b"x" * (4 * 1024 * 1024 + 1)).decode("ascii")
    with pytest.raises(ValueError, match="INGEST_FILE_TOO_LARGE"):
        Base64MarkdownReader().read(
            DocumentSource(source_name="sample.md", content_base64=oversized)
        )


def test_domain_and_application_have_no_infrastructure_imports() -> None:
    root = Path(__file__).parents[2] / "src" / "physics_review"
    forbidden = {"fastapi", "openai", "pint", "sympy", "sqlite3", "lean"}
    for package in (root / "domain", root / "application"):
        for path in package.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [item.name.split(".")[0] for item in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module.split(".")[0]]
                else:
                    continue
                assert forbidden.isdisjoint(names), f"forbidden import in {path}: {names}"
