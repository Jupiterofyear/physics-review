from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import ConfigDict, Field, field_validator

from physics_review.contracts.common import ContractModel, SourceSpan, ensure_aware


class DocumentSource(ContractModel):
    source_name: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1, max_length=5592412)

    @field_validator("source_name")
    @classmethod
    def validate_source_name(cls, value: str) -> str:
        if value != value.strip() or value in {".", ".."}:
            raise ValueError("INGEST_INVALID_SOURCE_NAME: source_name must be a file name")
        if any(separator in value for separator in ("/", "\\", ":")):
            raise ValueError("INGEST_INVALID_SOURCE_NAME: paths are not accepted")
        if not value.lower().endswith(".md"):
            raise ValueError("INGEST_UNSUPPORTED_EXTENSION: only .md files are accepted")
        return value


class BlockKind(StrEnum):
    heading = "heading"
    paragraph = "paragraph"
    list = "list"
    table = "table"
    code = "code"
    display_math = "display-math"
    thematic_break = "thematic-break"
    unknown = "unknown"


class DocumentSnapshot(ContractModel):
    id: str = Field(min_length=1)
    source_name: str = Field(min_length=1)
    media_type: Literal["text/markdown"] = "text/markdown"
    encoding: str = Field(min_length=1)
    byte_sha256: str = Field(min_length=64, max_length=64)
    text_sha256: str = Field(min_length=64, max_length=64)
    imported_at: datetime
    block_ids: list[str] = Field(default_factory=list)
    normalized_text: str = ""

    _aware_imported_at = field_validator("imported_at")(ensure_aware)


class DocumentReadResult(ContractModel):
    snapshot: DocumentSnapshot
    normalized_text: str


class SourceBlock(ContractModel):
    id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    sequence: int = Field(ge=0)
    kind: BlockKind
    span: SourceSpan
    raw_text: str
    raw_sha256: str = Field(min_length=64, max_length=64)
    parent_block_id: str | None = None


class FormulaStyle(StrEnum):
    inline = "inline"
    display = "display"
    environment = "environment"


class FormulaRecord(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)
    id: str = Field(min_length=1, alias="formula_id")
    document_id: str = Field(min_length=1)
    block_id: str = Field(min_length=1)
    sequence: int = Field(ge=0)
    style: FormulaStyle
    span: SourceSpan
    latex_raw: str
    latex_sha256: str = Field(min_length=64, max_length=64)
    parser_hints: dict[str, str] = Field(default_factory=dict)

    @property
    def formula_id(self) -> str:
        return self.id


class ImportedDocumentAggregate(ContractModel):
    document: DocumentSnapshot
    blocks: list[SourceBlock] = Field(default_factory=list)
    formulas: list[FormulaRecord] = Field(default_factory=list)
