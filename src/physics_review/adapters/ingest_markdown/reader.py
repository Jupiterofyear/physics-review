import base64
import binascii
import hashlib
from datetime import datetime, timezone

from physics_review.contracts.document import DocumentReadResult, DocumentSnapshot, DocumentSource

MAX_DOCUMENT_BYTES = 4 * 1024 * 1024


class Base64MarkdownReader:
    """Decode a document source and create its immutable normalized snapshot."""

    def read(self, source: DocumentSource) -> DocumentReadResult:
        if len(source.content_base64) > ((MAX_DOCUMENT_BYTES + 2) // 3) * 4 + 4:
            raise ValueError("INGEST_FILE_TOO_LARGE: decoded Markdown exceeds 4 MiB")
        try:
            content = base64.b64decode(source.content_base64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("INGEST_INVALID_BASE64: content_base64 is invalid") from exc
        if len(content) > MAX_DOCUMENT_BYTES:
            raise ValueError("INGEST_FILE_TOO_LARGE: decoded Markdown exceeds 4 MiB")

        encoding, text = self._decode(content)
        normalized_text = self._normalize_newlines(text)
        byte_sha256 = hashlib.sha256(content).hexdigest()
        text_sha256 = hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()
        document_id = f"DOC-{byte_sha256}"
        snapshot = DocumentSnapshot(
            id=document_id,
            source_name=source.source_name,
            encoding=encoding,
            byte_sha256=byte_sha256,
            text_sha256=text_sha256,
            imported_at=datetime.now(timezone.utc),
        )
        return DocumentReadResult(snapshot=snapshot, normalized_text=normalized_text)

    @staticmethod
    def _decode(content: bytes) -> tuple[str, str]:
        if content.startswith(b"\xef\xbb\xbf"):
            return "utf-8-sig", content.decode("utf-8-sig")
        if content.startswith(b"\xff\xfe"):
            return "utf-16", content.decode("utf-16")
        if content.startswith(b"\xfe\xff"):
            return "utf-16", content.decode("utf-16")
        try:
            return "utf-8", content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(
                "INGEST_UNSUPPORTED_ENCODING: expected UTF-8 or UTF-16 Markdown"
            ) from exc

    @staticmethod
    def _normalize_newlines(text: str) -> str:
        return text.replace("\r\n", "\n").replace("\r", "\n")
