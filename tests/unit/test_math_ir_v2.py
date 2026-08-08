from __future__ import annotations

import hashlib

import pytest

from physics_review.adapters.lean_review.compiler import LeanCompiler
from physics_review.adapters.lean_review.declaration_emitter import LeanDeclarationEmitter
from physics_review.adapters.lean_review.strategy_assembler import (
    LeanStrategyAssembler,
    assemble_source,
)
from physics_review.adapters.restricted_latex import RestrictedLatexError, RestrictedMathLatexParser
from physics_review.contracts.formalization import (
    BranchCaseCandidate,
    ConfirmedFormalization,
    FormalPropositionCandidate,
    LogicBlockCandidate,
    LogicBlockKind,
    MathExpressionCandidate,
    SymbolInterpretationCandidate,
)
from physics_review.contracts.math_ir import ProofTacticIR
from physics_review.domain.math_ir import MathIRCompiler, MathIRNormalizer, MathIRValidationError


def test_field_simp_remaining_goals_strategy_is_closed_and_safe() -> None:
    source = LeanStrategyAssembler().emit(
        {
            "kind": "sequence",
            "tactics": [
                {
                    "name": "field_simp",
                    "hypothesis_refs": ["hx"],
                    "on_remaining_goals": "ring",
                }
            ],
        },
        confirmed_hypotheses=["hx"],
    )
    assert source == "  field_simp [hx] <;> ring"
    assert assemble_source("theorem demo (x : Real) (hx : x != 0) : x = x", source).endswith(
        "  field_simp [hx] <;> ring\n"
    )

    with pytest.raises(MathIRValidationError, match="unsafe remaining-goals tactic"):
        LeanStrategyAssembler().emit(
            {
                "kind": "sequence",
                "tactics": [
                    {"name": "field_simp", "on_remaining_goals": "linarith"},
                ],
            }
        )
    with pytest.raises(ValueError, match="only field_simp"):
        ProofTacticIR(name="ring", on_remaining_goals="ring")
    with pytest.raises(MathIRValidationError, match="not compiler-generated"):
        assemble_source(
            "theorem demo : True",
            "  field_simp [hx] <;> ring; aesop",
        )


def _symbol(
    symbol_id: str = "SYM-x",
    *,
    type_ir: dict | str = "Real",
    dimension_ir: dict | None = None,
) -> SymbolInterpretationCandidate:
    return SymbolInterpretationCandidate(
        symbol_id=symbol_id,
        surface_name=symbol_id,
        source_object_ids=["OBJ-1"],
        meaning=symbol_id,
        formal_name=symbol_id.replace("SYM-", ""),
        sort="Real",
        domain="real",
        type_ir=type_ir,
        quantifier="forall",
        dimension_ir={} if dimension_ir is None else dimension_ir,
        scope_logic_block_id="LB-1",
    )


def _predicate(expression_id: str, math_ir: dict) -> MathExpressionCandidate:
    return MathExpressionCandidate(
        expression_id=expression_id,
        source_object_ids=["OBJ-1"],
        source_formula_ids=["FORM-1"],
        role="predicate",
        math_ir=math_ir,
    )


def _rational_candidates() -> tuple[
    list[SymbolInterpretationCandidate], list[MathExpressionCandidate], dict
]:
    x = {"node": "var", "symbol_ref": "SYM-x"}
    zero = {"node": "int", "value": 0}
    one = {"node": "int", "value": 1}
    denominator = {"node": "var", "symbol_ref": "SYM-x"}
    left = {
        "node": "div",
        "division_semantics": "partial",
        "numerator": {
            "node": "sub",
            "left": {"node": "pow_nat", "base": x, "exponent": 2},
            "right": one,
        },
        "denominator": denominator,
    }
    right = {
        "node": "sub",
        "left": x,
        "right": {
            "node": "div",
            "division_semantics": "partial",
            "numerator": one,
            "denominator": denominator,
        },
    }
    symbols = [_symbol()]
    expressions = [_predicate("EXPR-domain", {"node": "ne", "left": x, "right": zero})]
    expressions.append(_predicate("EXPR-goal", {"node": "eq", "left": left, "right": right}))
    root = {
        "ir_version": "math-ir-v2",
        "binders": [{"symbol_ref": "SYM-x", "quantifier": "forall"}],
        "hypotheses": [{"node": "predicate_ref", "expression_ref": "EXPR-domain"}],
        "goal": {"node": "predicate_ref", "expression_ref": "EXPR-goal"},
    }
    return symbols, expressions, root


def test_rational_identity_compiles_to_real_math_statement() -> None:
    symbols, expressions, root = _rational_candidates()
    proposition = FormalPropositionCandidate(
        proposition_id="PROP-1",
        logic_block_id="LB-1",
        relation_kind="equality",
        formal_ir=root,
        source_object_ids=["OBJ-1"],
        conclusion_formula_ids=["FORM-1"],
    )
    compiled = MathIRCompiler().compile_proposition(proposition, symbols, expressions)
    assert compiled.binders == (("x", "Real", "SYM-x"),)
    assert "=" in compiled.goal
    assert len(compiled.obligations) == 1

    block = LogicBlockCandidate(
        logic_block_id="LB-1",
        kind=LogicBlockKind.linear,
        source_object_ids=["OBJ-1"],
        conclusion_formula_ids=["FORM-1"],
    )
    confirmed = ConfirmedFormalization(
        formalization_version_id="FORM-V2",
        document_id="DOC-1",
        source_index_version="INDEX-1",
        ir_version="math-ir-v2",
        confirmed_logic_blocks=[block],
        confirmed_symbols=symbols,
        confirmed_expressions=expressions,
        confirmed_propositions=[proposition],
        canonical_sha256="a" * 64,
    )
    task = LeanCompiler().compile(confirmed)[0]
    assert "(x : Real)" in task.generated_source
    assert "x" in task.generated_source and "field_simp" in task.generated_source
    assert (
        task.theorem_declaration_sha256
        == hashlib.sha256(task.theorem_declaration.encode("utf-8")).hexdigest()
    )


def test_math_ir_rejects_missing_type_and_dimension() -> None:
    with pytest.raises(MathIRValidationError) as missing_type:
        MathIRCompiler().check_expression(
            {"node": "var", "symbol_ref": "SYM-x"},
            [_symbol().model_copy(update={"type_ir": None})],
        )
    assert missing_type.value.code == "MATH_IR_TYPE_REQUIRED"

    with pytest.raises(MathIRValidationError) as missing_dimension:
        MathIRCompiler().check_expression(
            {"node": "var", "symbol_ref": "SYM-x"},
            [_symbol().model_copy(update={"dimension_ir": None})],
        )
    assert missing_dimension.value.code == "MATH_IR_DIMENSION_UNKNOWN"


def test_math_ir_rejects_unresolved_denominator_and_scope_errors() -> None:
    expression = {
        "node": "div",
        "division_semantics": "partial",
        "numerator": {"node": "int", "value": 1},
        "denominator": {"node": "var", "symbol_ref": "SYM-x"},
    }
    missing_expression = _predicate(
        "EXPR-missing",
        {"node": "eq", "left": expression, "right": {"node": "int", "value": 1}},
    )
    proposition = FormalPropositionCandidate(
        proposition_id="PROP-1",
        logic_block_id="LB-1",
        relation_kind="equality",
        formal_ir={
            "ir_version": "math-ir-v2",
            "binders": [{"symbol_ref": "SYM-x", "quantifier": "forall"}],
            "hypotheses": [],
            "goal": {"node": "predicate_ref", "expression_ref": "EXPR-missing"},
        },
        source_object_ids=["OBJ-1"],
        conclusion_formula_ids=["FORM-1"],
    )
    with pytest.raises(MathIRValidationError) as domain_error:
        MathIRCompiler().compile_proposition(proposition, [_symbol()], [missing_expression])
    assert domain_error.value.code == "MATH_IR_DIVISION_DOMAIN_UNDISCHARGED"

    with pytest.raises(MathIRValidationError) as scope_error:
        MathIRCompiler().compile_proposition(
            proposition.model_copy(
                update={
                    "formal_ir": {
                        **proposition.formal_ir,
                        "goal": {"node": "var", "symbol_ref": "SYM-x"},
                    }
                }
            ),
            [_symbol()],
        )
    assert scope_error.value.code == "MATH_IR_UNKNOWN_NODE"

    undeclared = proposition.model_copy(
        update={
            "formal_ir": {
                **proposition.formal_ir,
                "goal": {"node": "predicate_ref", "expression_ref": "EXPR-unknown"},
            }
        }
    )
    with pytest.raises(MathIRValidationError) as undeclared_error:
        MathIRCompiler().compile_proposition(undeclared, [_symbol()], [missing_expression])
    assert undeclared_error.value.code == "MATH_IR_UNKNOWN_REFERENCE"


def test_restricted_latex_is_fully_consuming_and_rejects_implicit_multiplication() -> None:
    parser = RestrictedMathLatexParser()
    parsed = parser.parse(r"\frac{x^2-1}{x}", {"x": "SYM-x"})
    assert parsed["node"] == "div"
    assert parser.parse(r"x^{2}", {"x": "SYM-x"})["node"] == "pow_nat"
    assert parser.parse(r"\left|x\right| \le 2", {"x": "SYM-x"})["node"] == "le"
    assert parser.parse(r"x=1 \land x\ne0", {"x": "SYM-x"})["node"] == "and"
    assert parser.parse(r"x=1 \to x\ne0", {"x": "SYM-x"})["node"] == "implies"
    assert parser.parse(r"\alpha+1", {"alpha": "SYM-alpha"})["node"] == "add"
    with pytest.raises(RestrictedLatexError) as implicit:
        parser.parse("2x", {"x": "SYM-x"})
    assert implicit.value.code == "LATEX_SUBSET_AMBIGUOUS_JUXTAPOSITION"
    with pytest.raises(RestrictedLatexError) as unknown:
        parser.parse(r"\unknown{x}", {"x": "SYM-x"})
    assert unknown.value.code == "LATEX_SUBSET_UNKNOWN_COMMAND"


def test_normalizer_requires_explicit_version_and_rejects_unsupported_type() -> None:
    with pytest.raises(MathIRValidationError) as version_error:
        MathIRNormalizer().normalize({"binders": [], "hypotheses": [], "goal": {"node": "false"}})
    assert version_error.value.code == "MATH_IR_VERSION_REQUIRED"
    with pytest.raises(MathIRValidationError) as type_error:
        MathIRCompiler().check_expression(
            {"node": "var", "symbol_ref": "SYM-x"}, [_symbol(type_ir="Complex")]
        )
    assert type_error.value.code == "MATH_IR_UNSUPPORTED_TYPE"
    rational_literal = MathIRCompiler().check_expression(
        {
            "node": "add",
            "operands": [
                {"node": "int", "value": 1},
                {"node": "rat", "numerator": 1, "denominator": 2},
            ],
        },
        [],
    )
    assert rational_literal.type_info.name == "Rat"


def test_lean_emitters_reject_untrusted_identifiers_and_tactics() -> None:
    with pytest.raises(MathIRValidationError) as declaration_error:
        LeanDeclarationEmitter()._check_identifier("bad; exact True")
    assert declaration_error.value.code == "LEAN_EMIT_UNSAFE_IDENTIFIER"
    with pytest.raises(MathIRValidationError) as strategy_error:
        LeanStrategyAssembler().emit(
            {"kind": "sequence", "tactics": [{"name": "exact", "hypothesis_refs": []}]}
        )
    assert strategy_error.value.code == "LEAN_EMIT_UNSAFE_IDENTIFIER"


def test_branching_math_template_keeps_coverage_and_exclusivity_separate() -> None:
    symbols = [_symbol()]
    expressions = [
        _predicate(
            "EXPR-b1",
            {
                "node": "ne",
                "left": {"node": "var", "symbol_ref": "SYM-x"},
                "right": {"node": "int", "value": 0},
            },
        ),
        _predicate(
            "EXPR-b2",
            {
                "node": "eq",
                "left": {"node": "var", "symbol_ref": "SYM-x"},
                "right": {"node": "int", "value": 0},
            },
        ),
        _predicate(
            "EXPR-c1",
            {
                "node": "eq",
                "left": {"node": "var", "symbol_ref": "SYM-x"},
                "right": {"node": "var", "symbol_ref": "SYM-x"},
            },
        ),
        _predicate(
            "EXPR-c2",
            {
                "node": "ne",
                "left": {"node": "var", "symbol_ref": "SYM-x"},
                "right": {"node": "int", "value": 1},
            },
        ),
    ]
    proposition = FormalPropositionCandidate(
        proposition_id="PROP-branches",
        logic_block_id="LB-branches",
        relation_kind="cases",
        formal_ir={
            "ir_version": "math-ir-v2",
            "binders": [{"symbol_ref": "SYM-x", "quantifier": "forall"}],
            "hypotheses": [],
            "goal": {
                "node": "or",
                "operands": [
                    {"node": "predicate_ref", "expression_ref": "EXPR-b1"},
                    {"node": "predicate_ref", "expression_ref": "EXPR-b2"},
                ],
            },
        },
        source_object_ids=["OBJ-1"],
        conclusion_formula_ids=["FORM-1"],
        branch_cases=[
            BranchCaseCandidate(
                branch_id="B-1",
                condition_expression_id="EXPR-b1",
                conclusion_expression_id="EXPR-c1",
            ),
            BranchCaseCandidate(
                branch_id="B-2",
                condition_expression_id="EXPR-b2",
                conclusion_expression_id="EXPR-c2",
            ),
        ],
    )
    block = LogicBlockCandidate(
        logic_block_id="LB-branches",
        kind=LogicBlockKind.branching,
        source_object_ids=["OBJ-1"],
        conclusion_formula_ids=["FORM-1"],
        mutually_exclusive=True,
    )
    confirmed = ConfirmedFormalization(
        formalization_version_id="FORM-BRANCHES",
        document_id="DOC-1",
        source_index_version="INDEX-1",
        ir_version="math-ir-v2",
        confirmed_logic_blocks=[block],
        confirmed_symbols=symbols,
        confirmed_expressions=expressions,
        confirmed_propositions=[proposition],
        canonical_sha256="b" * 64,
    )

    tasks = LeanCompiler().compile(confirmed)
    assert [task.task_kind for task in tasks] == [
        "branch-coverage",
        "branch-conclusion",
        "branch-conclusion",
        "branch-exclusivity",
    ]
    assert "x ≠ 0" in tasks[1].theorem_statement
    assert "x = x" in tasks[1].theorem_statement
    assert "x = 0" in tasks[2].theorem_statement
    assert "x ≠ 1" in tasks[2].theorem_statement
    assert tasks[-1].proof_strategy_source == "  aesop"


def test_branching_without_conclusions_never_proves_each_condition() -> None:
    symbols = [_symbol()]
    expressions = [
        _predicate(
            "EXPR-b1",
            {
                "node": "ne",
                "left": {"node": "var", "symbol_ref": "SYM-x"},
                "right": {"node": "int", "value": 0},
            },
        ),
        _predicate(
            "EXPR-b2",
            {
                "node": "eq",
                "left": {"node": "var", "symbol_ref": "SYM-x"},
                "right": {"node": "int", "value": 0},
            },
        ),
    ]
    proposition = FormalPropositionCandidate(
        proposition_id="PROP-branches-missing",
        logic_block_id="LB-branches-missing",
        relation_kind="cases",
        formal_ir={
            "ir_version": "math-ir-v2",
            "binders": [{"symbol_ref": "SYM-x", "quantifier": "forall"}],
            "hypotheses": [],
            "goal": {
                "node": "or",
                "operands": [
                    {"node": "predicate_ref", "expression_ref": "EXPR-b1"},
                    {"node": "predicate_ref", "expression_ref": "EXPR-b2"},
                ],
            },
        },
        source_object_ids=["OBJ-1"],
        conclusion_formula_ids=["FORM-1"],
    )
    block = LogicBlockCandidate(
        logic_block_id="LB-branches-missing",
        kind=LogicBlockKind.branching,
        source_object_ids=["OBJ-1"],
        conclusion_formula_ids=["FORM-1"],
        mutually_exclusive=True,
    )
    confirmed = ConfirmedFormalization(
        formalization_version_id="FORM-BRANCHES-MISSING",
        document_id="DOC-1",
        source_index_version="INDEX-1",
        ir_version="math-ir-v2",
        confirmed_logic_blocks=[block],
        confirmed_symbols=symbols,
        confirmed_expressions=expressions,
        confirmed_propositions=[proposition],
        canonical_sha256="c" * 64,
    )

    tasks = LeanCompiler().compile(confirmed)
    assert [task.task_kind for task in tasks] == ["branch-coverage", "branch-exclusivity"]
    assert all("branch-conclusion" not in task.task_kind for task in tasks)
    assert tasks[0].diagnostics == ["PROOF_BRANCH_CONCLUSION_METADATA_MISSING"]


def test_function_derivative_and_absolute_approximation_keep_types_and_dimensions() -> None:
    x = _symbol("SYM-x", dimension_ir={"L": 1})
    f = _symbol(
        "SYM-f",
        type_ir={"type": "Function", "arguments": ["Real"], "result": "Real"},
        dimension_ir={"arguments": [{"L": 1}], "result": {}},
    )
    epsilon = _symbol("SYM-epsilon", dimension_ir={"L": 1})
    symbols = [x, f, epsilon]
    compiler = MathIRCompiler()

    application = compiler.check_expression(
        {
            "node": "app",
            "function": {"node": "var", "symbol_ref": "SYM-f"},
            "arguments": [{"node": "var", "symbol_ref": "SYM-x"}],
        },
        symbols,
    )
    assert application.type_info.name == "Real"
    assert application.dimension == {}

    derivative = compiler.check_expression(
        {
            "node": "deriv",
            "function": {"node": "var", "symbol_ref": "SYM-f"},
            "at": {"node": "var", "symbol_ref": "SYM-x"},
        },
        symbols,
    )
    assert derivative.dimension == {"L": -1}
    assert [item.kind for item in derivative.obligations] == ["differentiability"]

    approximation = compiler.check_formula(
        {
            "node": "approx_abs",
            "scope": "pointwise",
            "left": {"node": "var", "symbol_ref": "SYM-x"},
            "right": {"node": "var", "symbol_ref": "SYM-x"},
            "tolerance": {"node": "var", "symbol_ref": "SYM-epsilon"},
        },
        symbols,
    )
    assert approximation.obligations == ()
