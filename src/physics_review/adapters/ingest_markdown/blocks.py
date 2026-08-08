import hashlib
import re
from bisect import bisect_right

from physics_review.contracts.common import SourceSpan
from physics_review.contracts.document import (
    BlockKind,
    DocumentReadResult,
    SourceBlock,
)

_FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_HEADING_RE = re.compile(r"^ {0,3}#{1,6}(?:\s|$)")
_LIST_RE = re.compile(r"^ {0,3}(?:[-+*]|\d+[.)])\s+")
_THEMATIC_BREAK_RE = re.compile(r"^ {0,3}(?:(?:\*\s*){3,}|(?:-\s*){3,}|(?:_\s*){3,})$")
_DISPLAY_START_RE = re.compile(r"^\s*(?:\$\$|\\\[|\\begin\{[^}]+\})")


class MarkdownBlockParser:
    def parse(self, document: DocumentReadResult) -> list[SourceBlock]:
        text = document.normalized_text
        lines = text.splitlines(keepends=True)
        starts = self._line_starts(lines)
        blocks: list[SourceBlock] = []
        index = 0
        while index < len(lines):
            line = self._line_content(lines[index])
            if not line.strip():
                index += 1
                continue

            end_index, kind = self._consume_block(lines, index)
            start_offset = starts[index]
            end_offset = starts[end_index] if end_index < len(starts) else len(text)
            raw_text = text[start_offset:end_offset]
            sequence = len(blocks)
            block_id = f"BLOCK-{document.snapshot.id}-{sequence:04d}"
            blocks.append(
                SourceBlock(
                    id=block_id,
                    document_id=document.snapshot.id,
                    sequence=sequence,
                    kind=kind,
                    span=self._span(document.snapshot.id, text, start_offset, end_offset),
                    raw_text=raw_text,
                    raw_sha256=hashlib.sha256(raw_text.encode("utf-8")).hexdigest(),
                )
            )
            index = end_index
        return blocks

    @staticmethod
    def _line_starts(lines: list[str]) -> list[int]:
        starts: list[int] = []
        offset = 0
        for line in lines:
            starts.append(offset)
            offset += len(line)
        return starts

    @staticmethod
    def _line_content(line: str) -> str:
        return line.rstrip("\r\n")

    def _consume_block(self, lines: list[str], start: int) -> tuple[int, BlockKind]:
        line = self._line_content(lines[start])
        fence_match = _FENCE_RE.match(line)
        if fence_match:
            return self._consume_fenced_code(lines, start, fence_match.group(1)[0])
        if _HEADING_RE.match(line):
            return start + 1, BlockKind.heading
        if _THEMATIC_BREAK_RE.match(line):
            return start + 1, BlockKind.thematic_break
        if _DISPLAY_START_RE.match(line):
            return self._consume_display(lines, start), BlockKind.display_math
        if _LIST_RE.match(line):
            return self._consume_list(lines, start), BlockKind.list
        if self._is_table_start(lines, start):
            return self._consume_table(lines, start), BlockKind.table
        return self._consume_paragraph(lines, start), BlockKind.paragraph

    @staticmethod
    def _consume_fenced_code(
        lines: list[str], start: int, fence_char: str
    ) -> tuple[int, BlockKind]:
        opener = _FENCE_RE.match(MarkdownBlockParser._line_content(lines[start]))
        assert opener is not None
        fence_length = len(opener.group(1))
        index = start + 1
        while index < len(lines):
            candidate = MarkdownBlockParser._line_content(lines[index])
            if re.match(rf"^ {{0,3}}{re.escape(fence_char)}{{{fence_length},}}\s*$", candidate):
                return index + 1, BlockKind.code
            index += 1
        return len(lines), BlockKind.code

    def _consume_display(self, lines: list[str], start: int) -> int:
        opener = self._line_content(lines[start]).strip()
        if opener.startswith("$$"):
            if opener.count("$$") >= 2 and not opener.endswith("$$"):
                return start + 1
            for index in range(start + 1, len(lines)):
                if "$$" in self._line_content(lines[index]):
                    return index + 1
            return start + 1
        if opener.startswith(r"\["):
            for index in range(start + 1, len(lines)):
                if r"\]" in self._line_content(lines[index]):
                    return index + 1
            return start + 1
        environment_match = re.search(r"\\begin\{([^}]+)\}", opener)
        if environment_match:
            environment = re.escape(environment_match.group(1))
            end_re = re.compile(rf"\\end\{{{environment}\}}")
            for index in range(start + 1, len(lines)):
                if end_re.search(self._line_content(lines[index])):
                    return index + 1
        return start + 1

    def _consume_list(self, lines: list[str], start: int) -> int:
        index = start + 1
        while index < len(lines):
            line = self._line_content(lines[index])
            if not line.strip():
                break
            if _LIST_RE.match(line) or line.startswith((" ", "\t")):
                index += 1
                continue
            break
        return index

    def _consume_table(self, lines: list[str], start: int) -> int:
        index = start + 2
        while index < len(lines) and "|" in self._line_content(lines[index]):
            index += 1
        return index

    def _consume_paragraph(self, lines: list[str], start: int) -> int:
        index = start + 1
        while index < len(lines):
            line = self._line_content(lines[index])
            if not line.strip() or self._starts_block(lines, index):
                break
            index += 1
        return index

    def _starts_block(self, lines: list[str], index: int) -> bool:
        line = self._line_content(lines[index])
        return bool(
            _FENCE_RE.match(line)
            or _HEADING_RE.match(line)
            or _THEMATIC_BREAK_RE.match(line)
            or _DISPLAY_START_RE.match(line)
            or _LIST_RE.match(line)
            or self._is_table_start(lines, index)
        )

    @staticmethod
    def _is_table_start(lines: list[str], start: int) -> bool:
        if start + 1 >= len(lines):
            return False
        header = MarkdownBlockParser._line_content(lines[start])
        separator = MarkdownBlockParser._line_content(lines[start + 1])
        return "|" in header and bool(
            re.match(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$", separator)
        )

    @staticmethod
    def _span(document_id: str, text: str, start: int, end: int) -> SourceSpan:
        starts = [0]
        starts.extend(index + 1 for index, char in enumerate(text) if char == "\n")
        start_line, start_column = MarkdownBlockParser._position(starts, start)
        end_line, end_column = MarkdownBlockParser._position(starts, end)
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
