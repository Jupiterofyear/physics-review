import hashlib
import re
from typing import Literal, cast

from physics_review.contracts.document import BlockKind, ImportedDocumentAggregate
from physics_review.contracts.source import (
    ExplicitReference,
    SourceDiagnostic,
    SourceIndex,
    SourceObject,
    SourceObjectKind,
    SourceSnapshot,
)
from physics_review.domain.versioning import canonical_json, sha256_text


class SourceIndexBuilder:
    def build(
        self,
        aggregate: ImportedDocumentAggregate,
        diagnostics: list[SourceDiagnostic] | None = None,
    ) -> SourceIndex:
        document = aggregate.document
        snapshot = SourceSnapshot(
            document_id=document.id,
            source_name=document.source_name,
            raw_byte_sha256=document.byte_sha256,
            normalized_text_sha256=document.text_sha256,
            encoding=document.encoding,
            normalized_text=document.normalized_text,
            imported_at=document.imported_at,
        )
        objects: list[SourceObject] = []
        for block in aggregate.blocks:
            objects.append(
                SourceObject(
                    object_id=block.id,
                    document_id=document.id,
                    kind=self._block_kind(block.kind),
                    span=block.span,
                    raw_text=block.raw_text,
                    raw_sha256=block.raw_sha256,
                    parent_object_id=block.parent_block_id,
                    sequence=block.sequence,
                )
            )
        for formula in aggregate.formulas:
            objects.append(
                SourceObject(
                    object_id=formula.id,
                    document_id=document.id,
                    kind=SourceObjectKind.formula,
                    span=formula.span,
                    raw_text=formula.latex_raw,
                    raw_sha256=formula.latex_sha256,
                    parent_object_id=formula.block_id,
                    sequence=len(objects),
                )
            )
        references = self._references(document.id, document.normalized_text, aggregate)
        objects.extend(
            SourceObject(
                object_id=reference.reference_id,
                document_id=document.id,
                kind=SourceObjectKind.explicit_reference,
                span=reference.span,
                raw_text=document.normalized_text[
                    reference.span.start_offset : reference.span.end_offset
                ],
                raw_sha256=hashlib.sha256(
                    document.normalized_text[
                        reference.span.start_offset : reference.span.end_offset
                    ].encode("utf-8")
                ).hexdigest(),
                parent_object_id=reference.source_object_id,
                sequence=len(objects),
            )
            for reference in references
        )
        diagnostics = diagnostics or []
        version_payload = {
            "document_id": document.id,
            "normalized_text_sha256": document.text_sha256,
            "source_objects": [item.model_dump(mode="json") for item in objects],
            "formulas": [item.model_dump(mode="json") for item in aggregate.formulas],
            "explicit_references": [item.model_dump(mode="json") for item in references],
            "diagnostics": [item.model_dump(mode="json") for item in diagnostics],
        }
        source_index_version = "SRC-" + sha256_text(canonical_json(version_payload))
        return SourceIndex(
            document_id=document.id,
            source_snapshot=snapshot,
            source_index_version=source_index_version,
            source_objects=objects,
            formulas=aggregate.formulas,
            explicit_references=references,
            diagnostics=diagnostics,
        )

    @staticmethod
    def _block_kind(kind: BlockKind) -> SourceObjectKind:
        try:
            return SourceObjectKind(kind.value)
        except ValueError:
            return SourceObjectKind.unknown

    @staticmethod
    def _references(
        document_id: str,
        text: str,
        aggregate: ImportedDocumentAggregate,
    ) -> list[ExplicitReference]:
        block_by_offset = aggregate.blocks
        patterns = [
            (re.compile(r"\[[^\]]+\]\(([^)]+)\)"), "markdown-link"),
            (re.compile(r"\\(?:eq)?ref\{([^}]+)\}"), "formula-reference"),
            (
                re.compile(r"(?i)\b(?:eq(?:uation)?|formula)\s*\(?\s*([A-Za-z0-9_.:-]+)\s*\)?"),
                "text-reference",
            ),
        ]
        references: list[ExplicitReference] = []
        sequence = 0
        for pattern, kind in patterns:
            for match in pattern.finditer(text):
                owner = next(
                    (
                        block
                        for block in block_by_offset
                        if block.span.start_offset <= match.start() < block.span.end_offset
                    ),
                    None,
                )
                if owner is None:
                    continue
                span = SourceIndexBuilder._span(document_id, text, match.start(), match.end())
                reference_id = f"REF-{document_id}-{sequence:04d}"
                sequence += 1
                references.append(
                    ExplicitReference(
                        reference_id=reference_id,
                        document_id=document_id,
                        source_object_id=owner.id,
                        span=span,
                        target=match.group(1),
                        reference_kind=cast(
                            Literal["markdown-link", "formula-reference", "text-reference"],
                            kind,
                        ),
                    )
                )
        references.sort(key=lambda item: (item.span.start_offset, item.reference_id))
        return references

    @staticmethod
    def _span(document_id: str, text: str, start: int, end: int):
        from bisect import bisect_right

        starts = [0]
        starts.extend(index + 1 for index, char in enumerate(text) if char == "\n")
        start_line_index = bisect_right(starts, start) - 1
        end_line_index = bisect_right(starts, end) - 1
        from physics_review.contracts.common import SourceSpan

        return SourceSpan(
            document_id=document_id,
            start_offset=start,
            end_offset=end,
            start_line=start_line_index + 1,
            start_column=start - starts[start_line_index] + 1,
            end_line=end_line_index + 1,
            end_column=end - starts[end_line_index] + 1,
        )
