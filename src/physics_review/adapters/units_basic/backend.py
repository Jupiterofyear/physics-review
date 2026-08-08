import re
import time
from collections import Counter
from collections.abc import Mapping
from datetime import datetime, timezone

from sympy import Add, Mul, Pow, Symbol
from sympy.parsing.sympy_parser import parse_expr, standard_transformations

from physics_review.contracts.math import ParseDiagnostic
from physics_review.contracts.verification import DimensionalEvidence, DimensionalStatus


class BasicDimensionalBackend:
    _INCONSISTENT = object()

    def verify_equality(
        self,
        expression_ref: str,
        expression: str,
        units: Mapping[str, str],
    ) -> DimensionalEvidence:
        started = time.perf_counter()
        evidence = self._verify_equality(expression_ref, expression, units)
        return evidence.model_copy(
            update={
                "backend_name": "basic",
                "backend_version": "1",
                "adapter_version": "0.1.0",
                "duration_ms": max(0, int((time.perf_counter() - started) * 1000)),
                "created_at": datetime.now(timezone.utc),
            }
        )

    def _verify_equality(
        self,
        expression_ref: str,
        expression: str,
        units: Mapping[str, str],
    ) -> DimensionalEvidence:
        try:
            left, right = self._split_equality(expression)
            left_dimension = self._dimension(left, units)
            right_dimension = self._dimension(right, units)
        except ValueError as exc:
            return DimensionalEvidence(
                id=f"DIM-{expression_ref}",
                expression_ref=expression_ref,
                status=DimensionalStatus.unknown,
                normalized_input=expression,
                diagnostics=[
                    ParseDiagnostic(code="DIM_PARSE_ERROR", message=str(exc), severity="error")
                ],
            )
        if left_dimension is self._INCONSISTENT or right_dimension is self._INCONSISTENT:
            return DimensionalEvidence(
                id=f"DIM-{expression_ref}",
                expression_ref=expression_ref,
                status=DimensionalStatus.inconsistent,
                normalized_input=expression,
                left_dimension=None if left_dimension is self._INCONSISTENT else left_dimension,
                right_dimension=None if right_dimension is self._INCONSISTENT else right_dimension,
                diagnostics=[
                    ParseDiagnostic(
                        code="DIMENSION_MISMATCH",
                        message="terms in an addition or equality have incompatible dimensions",
                        severity="error",
                    )
                ],
            )
        if left_dimension is None or right_dimension is None:
            return DimensionalEvidence(
                id=f"DIM-{expression_ref}",
                expression_ref=expression_ref,
                status=DimensionalStatus.incomplete,
                normalized_input=expression,
                left_dimension=left_dimension,
                right_dimension=right_dimension,
                diagnostics=[
                    ParseDiagnostic(
                        code="DIM_UNDECLARED_UNIT",
                        message="at least one symbol has no declared unit",
                        severity="warning",
                    )
                ],
            )
        status = (
            DimensionalStatus.consistent
            if left_dimension == right_dimension
            else DimensionalStatus.inconsistent
        )
        diagnostics = (
            []
            if status == DimensionalStatus.consistent
            else [
                ParseDiagnostic(
                    code="DIMENSION_MISMATCH",
                    message="left and right dimensions differ",
                    severity="error",
                )
            ]
        )
        return DimensionalEvidence(
            id=f"DIM-{expression_ref}",
            expression_ref=expression_ref,
            status=status,
            normalized_input=expression,
            left_dimension=left_dimension,
            right_dimension=right_dimension,
            diagnostics=diagnostics,
        )

    def verify_obligation(self, obligation):
        expression = obligation.dimensional_expression or obligation.conclusion_expression
        units = {item.name: item.unit for item in obligation.symbol_declarations if item.unit}
        evidence = self.verify_equality(obligation.id, expression, units)
        return evidence.model_copy(
            update={"document_id": obligation.document_id, "obligation_id": obligation.id}
        )

    @staticmethod
    def _split_equality(expression: str) -> tuple[str, str]:
        if "=" not in expression or "==" in expression:
            raise ValueError("dimensional check requires one equality sign")
        left, right = expression.split("=", 1)
        return left.strip(), right.strip()

    def _dimension(self, expression: str, units: Mapping[str, str]):
        parsed = parse_expr(expression, transformations=standard_transformations, evaluate=False)
        dimension = self._expression_dimension(parsed, units)
        if dimension is self._INCONSISTENT:
            return self._INCONSISTENT
        return self._format_dimension(dimension) if dimension is not None else None

    def _expression_dimension(self, expression, units: Mapping[str, str]):
        if expression.is_Number:
            return Counter()
        if isinstance(expression, Symbol):
            return self._parse_dimension(units.get(str(expression)))
        if isinstance(expression, Add):
            dimensions = [self._expression_dimension(term, units) for term in expression.args]
            if not dimensions or any(item is None for item in dimensions):
                return None
            if any(item is self._INCONSISTENT for item in dimensions):
                return self._INCONSISTENT
            if any(item != dimensions[0] for item in dimensions[1:]):
                return self._INCONSISTENT
            return dimensions[0]
        if isinstance(expression, Mul):
            result: Counter[str] = Counter()
            for factor in expression.args:
                dimension = self._expression_dimension(factor, units)
                if dimension is None:
                    return None
                result.update(dimension)
            return Counter({key: value for key, value in result.items() if value != 0})
        if isinstance(expression, Pow):
            base_dimension = self._expression_dimension(expression.base, units)
            if base_dimension is None or not expression.exp.is_number:
                return None
            exponent = float(expression.exp)
            return Counter(
                {
                    key: value * exponent
                    for key, value in base_dimension.items()
                    if value * exponent != 0
                }
            )
        return None

    @staticmethod
    def _parse_dimension(value: str | None):
        if value is None:
            return None
        result: Counter[str] = Counter()
        tokens = re.findall(r"([A-Za-z][A-Za-z0-9]*)(?:\^([-+]?\d+(?:\.\d+)?))?", value)
        if not tokens:
            return None
        denominator = False
        for token in re.split(r"([*/])", value):
            token = token.strip()
            if not token:
                continue
            if token == "/":
                denominator = True
                continue
            if token == "*":
                denominator = False
                continue
            match = re.fullmatch(r"([A-Za-z][A-Za-z0-9]*)(?:\^([-+]?\d+(?:\.\d+)?))?", token)
            if match is None:
                return None
            exponent = float(match.group(2) or 1)
            result[match.group(1)] += -exponent if denominator else exponent  # type: ignore[assignment]
        return result

    @staticmethod
    def _format_dimension(dimension: Counter) -> str:
        if not dimension:
            return "1"
        numerator: list[str] = []
        denominator: list[str] = []
        for name in sorted(dimension):
            exponent = dimension[name]
            if exponent == 0:
                continue
            if exponent > 0:
                target = numerator
                value = exponent
            else:
                target = denominator
                value = -exponent
            target.append(name if value == 1 else f"{name}^{value:g}")
        left = " * ".join(numerator) or "1"
        return left if not denominator else f"{left} / {' * '.join(denominator)}"
