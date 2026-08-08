import re
from collections.abc import Sequence

from physics_review.contracts.common import ReviewStatus
from physics_review.contracts.conditions import (
    ApproximationSpecification,
    ApproximationValidation,
    Condition,
    ConditionKind,
    ScopeKind,
)
from physics_review.contracts.math import ParsedExpression


class ConditionAnalyzer:
    def analyze(
        self,
        parsed: ParsedExpression,
        *,
        scope_kind: ScopeKind = ScopeKind.step,
        scope_ref: str = "step",
        source_refs: Sequence[str] = (),
    ) -> list[Condition]:
        if parsed.expression_text is None:
            return []
        conditions: list[Condition] = []
        expression = parsed.expression_text
        for index, statement in enumerate(self._condition_statements(expression)):
            conditions.append(
                Condition(
                    id=f"COND-{parsed.formula_id}-{index:04d}",
                    statement=statement,
                    formal_expression=statement,
                    formal_language="sympy-text-v1",
                    kind=ConditionKind.mathematical,
                    scope_kind=scope_kind,
                    scope_ref=scope_ref,
                    supports=list(source_refs) or [parsed.formula_id],
                    status=ReviewStatus.unverified,
                )
            )
        return conditions

    def analyze_obligation(
        self,
        parsed: ParsedExpression,
        *,
        scope_kind: ScopeKind = ScopeKind.step,
        scope_ref: str = "step",
        source_refs: Sequence[str] = (),
    ) -> list[Condition]:
        return self.analyze(
            parsed,
            scope_kind=scope_kind,
            scope_ref=scope_ref,
            source_refs=source_refs,
        )

    @staticmethod
    def _condition_statements(expression: str) -> list[str]:
        conditions: list[str] = []
        denominator_candidates = re.findall(
            r"Pow\((Symbol\('[^']+'\)), Integer\(-1\)\)",
            expression,
        )
        for denominator in denominator_candidates:
            condition = f"Ne({ConditionAnalyzer._symbol_name(denominator)}, 0)"
            if condition not in conditions:
                conditions.append(condition)

        radical_candidates = re.findall(
            r"Pow\((Symbol\('[^']+'\)), Rational\(1, 2\)\)",
            expression,
        )
        for radicand in radical_candidates:
            condition = f"Ge({ConditionAnalyzer._symbol_name(radicand)}, 0)"
            if condition not in conditions:
                conditions.append(condition)

        log_candidates = re.findall(
            r"(?:log|ln)\((Symbol\('[^']+'\))\)",
            expression,
        )
        for argument in log_candidates:
            condition = f"Gt({ConditionAnalyzer._symbol_name(argument)}, 0)"
            if condition not in conditions:
                conditions.append(condition)

        determinant_candidates = re.findall(r"Inverse\(([^)]+)\)", expression)
        for matrix in determinant_candidates:
            conditions.append(f"Ne(Det({matrix.strip()}), 0)")
        return conditions

    @staticmethod
    def _symbol_name(symbol_repr: str) -> str:
        match = re.fullmatch(r"Symbol\('([^']+)'\)", symbol_repr)
        return match.group(1) if match else symbol_repr.strip()

    def validate_approximation(
        self,
        specification: ApproximationSpecification,
    ) -> ApproximationValidation:
        diagnostics: list[str] = []
        if (
            specification.error_measure in {"relative", "scaled"}
            and not specification.scale_expression
        ):
            diagnostics.append("scale_expression is required for relative or scaled error")
        if not specification.tolerance_expression.strip():
            diagnostics.append("tolerance_expression must not be empty")
        if not specification.parameter_region:
            diagnostics.append("parameter_region must specify where the approximation applies")
        return ApproximationValidation(
            condition_id=specification.condition_id,
            status=ReviewStatus.incomplete if diagnostics else ReviewStatus.unverified,
            diagnostics=diagnostics,
        )
