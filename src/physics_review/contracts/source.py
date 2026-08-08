from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import Field, field_validator, model_validator

from physics_review.contracts.common import SourceSpan, VersionedContractModel, ensure_aware
from physics_review.contracts.document import FormulaRecord


class SourceSnapshot(VersionedContractModel):
    document_id: str = Field(min_length=1)
    source_name: str = Field(min_length=1)
    raw_byte_sha256: str = Field(min_length=64, max_length=64)
    normalized_text_sha256: str = Field(min_length=64, max_length=64)
    encoding: str = Field(min_length=1)
    normalized_text: str
    imported_at: datetime

    _aware_imported_at = field_validator("imported_at")(ensure_aware)


class SourceObjectKind(StrEnum):
    heading = "heading"
    paragraph = "paragraph"
    list = "list"
    table = "table"
    code = "code"
    formula = "formula"
    explicit_reference = "explicit-reference"
    display_math = "display-math"
    thematic_break = "thematic-break"
    unknown = "unknown"


class SourceObject(VersionedContractModel):
    object_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    kind: SourceObjectKind
    span: SourceSpan
    raw_text: str
    raw_sha256: str = Field(min_length=64, max_length=64)
    parent_object_id: str | None = None
    sequence: int = Field(ge=0)


class ExplicitReference(VersionedContractModel):
    reference_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    source_object_id: str = Field(min_length=1)
    span: SourceSpan
    target: str = Field(min_length=1)
    reference_kind: Literal["markdown-link", "formula-reference", "text-reference"]


class SourceDiagnostic(VersionedContractModel):
    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    severity: Literal["warning", "error"]
    span: SourceSpan | None = None
    details: dict[str, str] = Field(default_factory=dict)


class FormulaScanResult(VersionedContractModel):
    formulas: list[FormulaRecord] = Field(default_factory=list)
    diagnostics: list[SourceDiagnostic] = Field(default_factory=list)


class SourceIndex(VersionedContractModel):
    document_id: str = Field(min_length=1)
    source_snapshot: SourceSnapshot
    source_index_version: str = Field(min_length=1)
    source_objects: list[SourceObject] = Field(default_factory=list)
    formulas: list[FormulaRecord] = Field(default_factory=list)
    explicit_references: list[ExplicitReference] = Field(default_factory=list)
    diagnostics: list[SourceDiagnostic] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_source_facts(self):
        if self.source_snapshot.document_id != self.document_id:
            raise ValueError("SOURCE_INDEX_DOCUMENT_MISMATCH")
        text = self.source_snapshot.normalized_text
        import hashlib

        if (
            hashlib.sha256(text.encode("utf-8")).hexdigest()
            != self.source_snapshot.normalized_text_sha256
        ):
            raise ValueError("SOURCE_NORMALIZED_TEXT_HASH_MISMATCH")
        object_ids: set[str] = set()
        for item in self.source_objects:
            if item.document_id != self.document_id or item.span.document_id != self.document_id:
                raise ValueError(f"SOURCE_OBJECT_DOCUMENT_MISMATCH: {item.object_id}")
            if item.object_id in object_ids:
                raise ValueError(f"SOURCE_DUPLICATE_OBJECT_ID: {item.object_id}")
            object_ids.add(item.object_id)
            self._validate_slice(item.object_id, item.span, item.raw_text, item.raw_sha256, text)
        for item in self.source_objects:
            if item.parent_object_id is not None and item.parent_object_id not in object_ids:
                raise ValueError(f"SOURCE_PARENT_OBJECT_UNKNOWN: {item.object_id}")
        formula_ids: set[str] = set()
        for formula in self.formulas:
            if (
                formula.document_id != self.document_id
                or formula.span.document_id != self.document_id
            ):
                raise ValueError(f"SOURCE_FORMULA_DOCUMENT_MISMATCH: {formula.id}")
            if formula.id in formula_ids:
                raise ValueError(f"SOURCE_DUPLICATE_FORMULA_ID: {formula.id}")
            formula_ids.add(formula.id)
            if formula.id not in object_ids:
                raise ValueError(f"SOURCE_FORMULA_OBJECT_UNKNOWN: {formula.id}")
            self._validate_slice(
                formula.id,
                formula.span,
                formula.latex_raw,
                formula.latex_sha256,
                text,
            )
            if formula.block_id not in object_ids:
                raise ValueError(f"SOURCE_FORMULA_BLOCK_UNKNOWN: {formula.id}")
        for reference in self.explicit_references:
            if reference.document_id != self.document_id:
                raise ValueError(f"SOURCE_REFERENCE_DOCUMENT_MISMATCH: {reference.reference_id}")
            if reference.source_object_id not in object_ids:
                raise ValueError(f"SOURCE_REFERENCE_OBJECT_UNKNOWN: {reference.reference_id}")
            if reference.span.document_id != self.document_id:
                raise ValueError(
                    f"SOURCE_REFERENCE_SPAN_DOCUMENT_MISMATCH: {reference.reference_id}"
                )
            if reference.span.end_offset > len(text):
                raise ValueError(f"SOURCE_REFERENCE_SPAN_OUT_OF_RANGE: {reference.reference_id}")
            self._validate_span_position(reference.reference_id, reference.span, text)
        return self

    @staticmethod
    def _validate_slice(
        object_id: str,
        span: SourceSpan,
        raw_text: str,
        raw_sha256: str,
        text: str,
    ) -> None:
        if span.start_offset > len(text) or span.end_offset > len(text):
            raise ValueError(f"SOURCE_SPAN_OUT_OF_RANGE: {object_id}")
        SourceIndex._validate_span_position(object_id, span, text)
        actual = text[span.start_offset : span.end_offset]
        if actual != raw_text:
            raise ValueError(f"SOURCE_SLICE_MISMATCH: {object_id}")
        import hashlib

        if hashlib.sha256(actual.encode("utf-8")).hexdigest() != raw_sha256:
            raise ValueError(f"SOURCE_SLICE_HASH_MISMATCH: {object_id}")

    @staticmethod
    def _validate_span_position(object_id: str, span: SourceSpan, text: str) -> None:
        starts = [0]
        starts.extend(index + 1 for index, char in enumerate(text) if char == "\n")

        def position(offset: int) -> tuple[int, int]:
            from bisect import bisect_right

            line_index = bisect_right(starts, offset) - 1
            return line_index + 1, offset - starts[line_index] + 1

        if (span.start_line, span.start_column) != position(span.start_offset):
            raise ValueError(f"SOURCE_START_POSITION_MISMATCH: {object_id}")
        if (span.end_line, span.end_column) != position(span.end_offset):
            raise ValueError(f"SOURCE_END_POSITION_MISMATCH: {object_id}")

    @property
    def snapshot(self) -> SourceSnapshot:
        return self.source_snapshot

    @property
    def objects(self) -> list[SourceObject]:
        return self.source_objects
