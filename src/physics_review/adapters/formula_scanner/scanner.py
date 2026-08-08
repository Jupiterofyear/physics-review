import hashlib
from bisect import bisect_right
from collections.abc import Sequence

from physics_review.contracts.common import SourceSpan
from physics_review.contracts.document import (
    DocumentReadResult,
    FormulaRecord,
    FormulaStyle,
    SourceBlock,
)
from physics_review.contracts.source import FormulaScanResult, SourceDiagnostic


class MarkdownFormulaScanner:
    """Register complete LaTeX delimiters without rewriting source characters."""

    def scan(
        self,
        document: DocumentReadResult,
        blocks: Sequence[SourceBlock],
    ) -> FormulaScanResult:
        text = document.normalized_text
        masked = self._mask_code_ranges(text, blocks)
        matches, diagnostics = self._scan_with_diagnostics(masked, document.snapshot.id)
        line_starts = self._line_starts(text)
        records: list[FormulaRecord] = []
        for sequence, match in enumerate(matches):
            start, end, style, hint = match
            block = self._containing_block(blocks, start)
            if block is None:
                continue
            latex_raw = text[start:end]
            formula_id = f"EQ-{document.snapshot.id}-{sequence:04d}"
            records.append(
                FormulaRecord(
                    formula_id=formula_id,
                    document_id=document.snapshot.id,
                    block_id=block.id,
                    sequence=sequence,
                    style=style,
                    span=self._span(document.snapshot.id, line_starts, start, end),
                    latex_raw=latex_raw,
                    latex_sha256=hashlib.sha256(latex_raw.encode("utf-8")).hexdigest(),
                    parser_hints=hint,
                )
            )
        return FormulaScanResult(formulas=records, diagnostics=diagnostics)

    def extract(
        self,
        document: DocumentReadResult,
        blocks: Sequence[SourceBlock],
    ) -> list[FormulaRecord]:
        return self.scan(document, blocks).formulas

    @staticmethod
    def _mask_code_ranges(text: str, blocks: Sequence[SourceBlock]) -> str:
        chars = list(text)
        for block in blocks:
            if block.kind.value == "code":
                for index in range(block.span.start_offset, block.span.end_offset):
                    if chars[index] != "\n":
                        chars[index] = " "
        return "".join(chars)

    def _scan(self, text: str) -> list[tuple[int, int, FormulaStyle, dict[str, str]]]:
        matches, _ = self._scan_with_diagnostics(text, "document")
        return matches

    def _scan_with_diagnostics(
        self, text: str, document_id: str
    ) -> tuple[list[tuple[int, int, FormulaStyle, dict[str, str]]], list[SourceDiagnostic]]:
        matches: list[tuple[int, int, FormulaStyle, dict[str, str]]] = []
        diagnostics: list[SourceDiagnostic] = []
        index = 0
        while index < len(text):
            if text.startswith(r"\(", index):
                end = text.find(r"\)", index + 2)
                if end >= 0:
                    matches.append((index, end + 2, FormulaStyle.inline, {"delimiter": r"\( \)"}))
                    index = end + 2
                    continue
                diagnostics.append(self._unclosed(document_id, text, index, "inline-parenthesis"))
                index += 2
                continue
            if text.startswith(r"\[", index):
                end = text.find(r"\]", index + 2)
                if end >= 0:
                    matches.append((index, end + 2, FormulaStyle.display, {"delimiter": r"\[ \]"}))
                    index = end + 2
                    continue
                diagnostics.append(self._unclosed(document_id, text, index, "display-bracket"))
                index += 2
                continue
            if text.startswith("$$", index):
                end = text.find("$$", index + 2)
                if end >= 0:
                    matches.append((index, end + 2, FormulaStyle.display, {"delimiter": "$$ $$"}))
                    index = end + 2
                    continue
                diagnostics.append(self._unclosed(document_id, text, index, "display-dollar"))
                index += 2
                continue
            if (
                text[index] == "$"
                and not self._escaped(text, index)
                and not text.startswith("$$", index)
            ):
                end = self._find_inline_dollar(text, index + 1)
                if end >= 0:
                    matches.append((index, end + 1, FormulaStyle.inline, {"delimiter": "$ $"}))
                    index = end + 1
                    continue
                diagnostics.append(self._unclosed(document_id, text, index, "inline-dollar"))
                index += 1
                continue
            if text.startswith(r"\begin{", index):
                begin_end = text.find("}", index + len(r"\begin{"))
                if begin_end >= 0:
                    environment = text[index + len(r"\begin{") : begin_end]
                    end_marker = rf"\end{{{environment}}}"
                    end = text.find(end_marker, begin_end + 1)
                    if end >= 0:
                        matches.append(
                            (
                                index,
                                end + len(end_marker),
                                FormulaStyle.environment,
                                {"environment": environment},
                            )
                        )
                        index = end + len(end_marker)
                        continue
                    diagnostics.append(
                        self._unclosed(document_id, text, index, f"environment:{environment}")
                    )
                    index = begin_end + 1
                    continue
            index += 1
        return matches, diagnostics

    def _unclosed(
        self, document_id: str, text: str, start: int, delimiter: str
    ) -> SourceDiagnostic:
        line_starts = self._line_starts(text)
        return SourceDiagnostic(
            code="FORMULA_UNCLOSED",
            message=f"formula delimiter is not closed: {delimiter}",
            severity="error",
            span=self._span(document_id, line_starts, start, min(len(text), start + 2)),
            details={"delimiter": delimiter},
        )

    @staticmethod
    def _find_inline_dollar(text: str, start: int) -> int:
        index = start
        while index < len(text):
            if text[index] == "$" and not MarkdownFormulaScanner._escaped(text, index):
                return index
            if text[index] == "\n":
                return -1
            index += 1
        return -1

    @staticmethod
    def _escaped(text: str, index: int) -> bool:
        backslashes = 0
        index -= 1
        while index >= 0 and text[index] == "\\":
            backslashes += 1
            index -= 1
        return backslashes % 2 == 1

    @staticmethod
    def _containing_block(blocks: Sequence[SourceBlock], offset: int) -> SourceBlock | None:
        for block in blocks:
            if block.span.start_offset <= offset < block.span.end_offset:
                return block
        return None

    @staticmethod
    def _line_starts(text: str) -> list[int]:
        starts = [0]
        starts.extend(index + 1 for index, char in enumerate(text) if char == "\n")
        return starts

    @staticmethod
    def _span(document_id: str, starts: list[int], start: int, end: int) -> SourceSpan:
        start_line, start_column = MarkdownFormulaScanner._position(starts, start)
        end_line, end_column = MarkdownFormulaScanner._position(starts, end)
        return SourceSpan(
            document_id=document_id,
            start_offset=start,
            end_offset=end,
            start_line=start_line,
            start_column=start_column,
            end_line=end_line,
            end_column=end_column,
        )

    @staticmethod
    def _position(starts: list[int], offset: int) -> tuple[int, int]:
        line_index = bisect_right(starts, offset) - 1
        return line_index + 1, offset - starts[line_index] + 1
