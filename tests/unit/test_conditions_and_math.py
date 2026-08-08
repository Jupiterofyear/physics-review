from physics_review.adapters.math_sympy import SympyMathBackend
from physics_review.contracts.common import ReviewStatus
from physics_review.contracts.conditions import ApproximationSpecification, ScopeKind
from physics_review.contracts.math import ParsedExpression
from physics_review.contracts.verification import MathObligation, ObligationKind
from physics_review.domain.conditions import ConditionAnalyzer


def test_condition_analyzer_generates_domain_conditions() -> None:
    parsed = ParsedExpression(
        formula_id="EQ-1",
        expression_text="Mul(Symbol('x'), Pow(Symbol('x'), Integer(-1)), Pow(Symbol('g'), Rational(1, 2)), log(Symbol('u')))",
        free_symbols=["g", "u", "x"],
        status=ReviewStatus.unverified,
    )

    conditions = ConditionAnalyzer().analyze(parsed, scope_kind=ScopeKind.step, scope_ref="STEP-1")

    assert {condition.formal_expression for condition in conditions} == {
        "Ne(x, 0)",
        "Ge(g, 0)",
        "Gt(u, 0)",
    }


def test_approximation_without_scale_or_region_is_incomplete() -> None:
    validation = ConditionAnalyzer().validate_approximation(
        ApproximationSpecification(
            condition_id="COND-1",
            exact_expression="F",
            approximate_expression="G",
            error_measure="relative",
            tolerance_expression="epsilon",
        )
    )

    assert validation.status == ReviewStatus.incomplete
    assert len(validation.diagnostics) == 2


def test_sympy_backend_requires_nonzero_denominator_and_proves_conditioned_identity() -> None:
    evidence = SympyMathBackend().verify(
        MathObligation(
            id="OB-1",
            kind=ObligationKind.equality,
            conclusion_expression="x/x - 1",
            symbol_declarations=[],
            timeout_seconds=5,
        )
    )

    assert evidence.result.value == "proved"
    assert any("x" in condition for condition in evidence.generated_condition_expressions)


def test_sympy_backend_distinguishes_false_identity() -> None:
    evidence = SympyMathBackend().verify(
        MathObligation(
            id="OB-2",
            kind=ObligationKind.equality,
            conclusion_expression="sqrt(x**2) - x",
            symbol_declarations=[],
            timeout_seconds=5,
        )
    )

    assert evidence.result.value == "disproved"
