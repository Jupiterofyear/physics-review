import base64

from physics_review.adapters.formula_scanner import MarkdownFormulaScanner
from physics_review.adapters.ingest_markdown import Base64MarkdownReader, MarkdownBlockParser
from physics_review.contracts.document import DocumentSource


def source(text: str) -> DocumentSource:
    return DocumentSource(
        source_name="sample.md",
        content_base64=base64.b64encode(text.encode("utf-8")).decode("ascii"),
    )


def test_reader_normalizes_newlines_but_keeps_byte_hash() -> None:
    reader = Base64MarkdownReader()
    first = reader.read(source("# 标题\r\n\r\n$x=1$\r\n"))
    second = reader.read(source("# 标题\n\n$x=1$\n"))

    assert first.normalized_text == "# 标题\n\n$x=1$\n"
    assert first.snapshot.text_sha256 == second.snapshot.text_sha256
    assert first.snapshot.byte_sha256 != second.snapshot.byte_sha256


def test_blocks_keep_exact_source_slices_and_skip_code_formulas() -> None:
    text = "# 标题\n\n说明 $x$。\n\n```python\nvalue = '$not_formula$'\n```\n\n- 条件一\n- 条件二\n"
    reader = Base64MarkdownReader()
    document = reader.read(source(text))
    blocks = MarkdownBlockParser().parse(document)
    formulas = MarkdownFormulaScanner().extract(document, blocks)

    assert [block.kind.value for block in blocks] == ["heading", "paragraph", "code", "list"]
    assert all(
        block.raw_text == document.normalized_text[block.span.start_offset : block.span.end_offset]
        for block in blocks
    )
    assert len(formulas) == 1
    assert formulas[0].latex_raw == "$x$"
    assert formulas[0].span.start_line == 3


def test_scanner_registers_inline_display_and_environment_formulas() -> None:
    text = "inline \\(x+y\\) and $$a=b$$.\n\n\\begin{equation}\nx=1\n\\end{equation}\n"
    reader = Base64MarkdownReader()
    document = reader.read(source(text))
    blocks = MarkdownBlockParser().parse(document)
    formulas = MarkdownFormulaScanner().extract(document, blocks)

    assert [formula.style.value for formula in formulas] == ["inline", "display", "environment"]
    assert all(
        formula.latex_raw
        == document.normalized_text[formula.span.start_offset : formula.span.end_offset]
        for formula in formulas
    )
    assert formulas[2].latex_raw == "\\begin{equation}\nx=1\n\\end{equation}"


def test_scanner_keeps_single_line_display_formula() -> None:
    text = "$$a=b$$\n"
    reader = Base64MarkdownReader()
    document = reader.read(source(text))
    blocks = MarkdownBlockParser().parse(document)
    formulas = MarkdownFormulaScanner().extract(document, blocks)

    assert len(formulas) == 1
    assert formulas[0].latex_raw == "$$a=b$$"


def test_incomplete_display_formula_does_not_swallow_following_text() -> None:
    text = "$$ incomplete\n\n随后是普通段落。\n"
    reader = Base64MarkdownReader()
    document = reader.read(source(text))
    blocks = MarkdownBlockParser().parse(document)
    formulas = MarkdownFormulaScanner().extract(document, blocks)

    assert formulas == []
    assert any("随后是普通段落" in block.raw_text for block in blocks)
