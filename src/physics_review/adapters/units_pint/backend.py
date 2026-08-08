import time
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from physics_review.contracts.math import ParseDiagnostic
from physics_review.contracts.verification import DimensionalEvidence, DimensionalStatus


class PintDimensionalBackend:
    def __init__(self, *, adapter_version: str = "0.1.0") -> None:
        self._adapter_version = adapter_version
        try:
            import pint

            self._backend_version = getattr(pint, "__version__", "unknown")
        except ImportError:
            self._backend_version = "unavailable"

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
                "backend_version": self._backend_version,
                "adapter_version": self._adapter_version,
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
            import pint
        except ImportError:
            return DimensionalEvidence(
                id=f"DIM-{expression_ref}",
                expression_ref=expression_ref,
                status=DimensionalStatus.unknown,
                normalized_input=expression,
                diagnostics=[
                    ParseDiagnostic(
                        code="DIM_PINT_UNAVAILABLE",
                        message="Pint is not installed; install the units extra to enable this backend",
                        severity="warning",
                    )
                ],
            )
        try:
            left, right = self._split_equality(expression)
            registry: Any = pint.UnitRegistry()
            namespace: dict[str, Any] = {
                name: 1 * registry.parse_units(unit) for name, unit in units.items()
            }
            left_value = registry.parse_expression(left, case_sensitive=False, **namespace)
            right_value = registry.parse_expression(right, case_sensitive=False, **namespace)
            left_dimension = str(left_value.dimensionality)
            right_dimension = str(right_value.dimensionality)
        except KeyError as exc:
            return self._incomplete(expression_ref, expression, f"unit is not declared: {exc}")
        except Exception as exc:
            if exc.__class__.__name__ in {"UndefinedUnitError", "UndefinedUnit"}:
                return self._incomplete(expression_ref, expression, str(exc))
            if exc.__class__.__name__ == "DimensionalityError":
                return DimensionalEvidence(
                    id=f"DIM-{expression_ref}",
                    expression_ref=expression_ref,
                    status=DimensionalStatus.inconsistent,
                    normalized_input=expression,
                    diagnostics=[
                        ParseDiagnostic(
                            code="DIMENSION_MISMATCH",
                            message=str(exc),
                            severity="error",
                        )
                    ],
                )
            return DimensionalEvidence(
                id=f"DIM-{expression_ref}",
                expression_ref=expression_ref,
                status=DimensionalStatus.unknown,
                normalized_input=expression,
                diagnostics=[
                    ParseDiagnostic(code="DIM_PINT_ERROR", message=str(exc), severity="error")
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
                    message="left and right Pint dimensions differ",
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

    def verify_obligation(self, obligation) -> DimensionalEvidence:
        expression = obligation.dimensional_expression
        if not expression:
            expression = obligation.conclusion_expression
        expression = self._normalize_expression(expression)
        units = {item.name: item.unit for item in obligation.symbol_declarations if item.unit}
        evidence = self.verify_equality(obligation.id, expression, units)
        return evidence.model_copy(
            update={
                "document_id": obligation.document_id,
                "obligation_id": obligation.id,
            }
        )

    @staticmethod
    def _split_equality(expression: str) -> tuple[str, str]:
        if expression.count("=") != 1 or "==" in expression:
            raise ValueError("dimensional check requires one equality sign")
        left, right = expression.split("=", 1)
        return left.strip(), right.strip()

    @staticmethod
    def _normalize_expression(expression: str) -> str:
        if not expression.startswith("Equality("):
            return expression
        try:
            from sympy import Add, Mul, Pow, Symbol
            from sympy.core.relational import Equality
            from sympy.parsing.sympy_parser import parse_expr, standard_transformations
            from sympy.printing.str import sstr

            def unevaluated(factory):
                def build(*args, **kwargs):
                    kwargs.pop("evaluate", None)
                    return factory(*args, evaluate=False, **kwargs)

                return build

            parsed = parse_expr(
                expression,
                local_dict={
                    "Equality": unevaluated(Equality),
                    "Add": unevaluated(Add),
                    "Mul": unevaluated(Mul),
                    "Pow": unevaluated(Pow),
                    "Symbol": Symbol,
                },
                transformations=standard_transformations,
                evaluate=False,
            )
            if isinstance(parsed, Equality):
                return f"{sstr(parsed.lhs)} = {sstr(parsed.rhs)}"
        except Exception:
            return expression
        return expression

    @staticmethod
    def _incomplete(expression_ref: str, expression: str, message: str) -> DimensionalEvidence:
        return DimensionalEvidence(
            id=f"DIM-{expression_ref}",
            expression_ref=expression_ref,
            status=DimensionalStatus.incomplete,
            normalized_input=expression,
            diagnostics=[
                ParseDiagnostic(code="DIM_UNDECLARED_UNIT", message=message, severity="warning")
            ],
        )
