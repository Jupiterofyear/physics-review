from physics_review.adapters.parser_latex import RestrictedLatexParser
from physics_review.contracts.common import ReviewStatus, SourceSpan
from physics_review.contracts.document import FormulaRecord, FormulaStyle
from physics_review.contracts.math import SymbolDeclaration


def formula(raw: str) -> FormulaRecord:
    return FormulaRecord(
        id="EQ-1",
        document_id="DOC-1",
        block_id="BLOCK-1",
        sequence=0,
        style=FormulaStyle.inline,
        span=SourceSpan(
            document_id="DOC-1",
            start_offset=0,
            end_offset=len(raw),
            start_line=1,
            start_column=1,
            end_line=1,
            end_column=len(raw) + 1,
        ),
        latex_raw=raw,
        latex_sha256="a" * 64,
    )


def test_parser_returns_canonical_expression_and_free_symbols() -> None:
    parsed = RestrictedLatexParser().parse(
        formula(r"\frac{x^2+1}{y}"),
        [SymbolDeclaration(name="x", domain="real"), SymbolDeclaration(name="y", domain="real")],
    )

    assert parsed.status == ReviewStatus.unverified
    assert parsed.expression_language == "srepr-v1"
    assert parsed.expression_text is not None
    assert parsed.free_symbols == ["x", "y"]


def test_parser_reports_undeclared_symbols_without_guessing_their_domain() -> None:
    parsed = RestrictedLatexParser().parse(formula(r"\sqrt{x^2}"), [])

    assert parsed.status == ReviewStatus.incomplete
    assert parsed.free_symbols == ["x"]
    assert parsed.declarations[0].domain is None
    assert parsed.diagnostics[0].code == "PARSE_UNDECLARED_SYMBOL"


def test_parser_reports_unsupported_commands_and_keeps_raw_formula_untouched() -> None:
    raw = r"\customoperator{x}"
    parsed = RestrictedLatexParser().parse(formula(raw), [])

    assert parsed.status == ReviewStatus.unsupported
    assert parsed.expression_text is None
    assert parsed.diagnostics[0].code == "PARSE_UNSUPPORTED"
    assert formula(raw).latex_raw == raw
