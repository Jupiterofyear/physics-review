import hashlib
import itertools
import time
from datetime import datetime, timezone

import mpmath
from sympy import Add, Mul, Pow, Symbol, lambdify, simplify
from sympy.core.relational import Equality, Relational
from sympy.parsing.sympy_parser import parse_expr, standard_transformations
from sympy.printing.repr import srepr

from physics_review.contracts.math import ParseDiagnostic
from physics_review.contracts.review import BackendEvidence, BackendIdentity, BackendResult
from physics_review.contracts.verification import MathObligation, ObligationKind


class NumericSamplingBackend:
    def __init__(
        self,
        *,
        precision_digits: int = 80,
        sample_values: tuple[int, ...] = (-3, -1, 1, 2, 3),
        adapter_version: str = "0.1.0",
    ) -> None:
        self._precision_digits = precision_digits
        self._sample_values = sample_values
        self._identity = BackendIdentity(
            name="sympy-numeric-sampling",
            version="1.14.0",
            adapter_version=adapter_version,
        )

    @property
    def identity(self) -> BackendIdentity:
        return self._identity

    def verify(self, obligation: MathObligation) -> BackendEvidence:
        started = time.perf_counter()
        normalized_input = self._normalized_input(obligation)
        evidence_key = f"{obligation.id}\n{self.identity.name}\n{normalized_input}"
        evidence_id = f"EVID-{hashlib.sha256(evidence_key.encode()).hexdigest()[:24]}"
        try:
            result, counterexample, diagnostics = self._sample(obligation)
        except Exception as exc:
            result = BackendResult.error
            counterexample = None
            diagnostics = [
                ParseDiagnostic(code="MATH_NUMERIC_ERROR", message=str(exc), severity="error")
            ]
        return BackendEvidence(
            id=evidence_id,
            obligation_id=obligation.id,
            document_id=obligation.document_id,
            backend=self.identity,
            result=result,
            normalized_input=normalized_input,
            counterexample=counterexample,
            source_refs=list(obligation.source_refs),
            diagnostics=diagnostics,
            duration_ms=max(0, int((time.perf_counter() - started) * 1000)),
            created_at=datetime.now(timezone.utc),
        )

    def _sample(self, obligation: MathObligation):
        if obligation.kind not in {ObligationKind.equality, ObligationKind.substitution}:
            return (
                BackendResult.error,
                None,
                [
                    ParseDiagnostic(
                        code="MATH_NUMERIC_KIND_UNSUPPORTED",
                        message="numeric sampling only handles equality and substitution obligations",
                        severity="error",
                    )
                ],
            )
        local = {item.name: Symbol(item.name) for item in obligation.symbol_declarations}

        def unevaluated(factory):
            def build(*args, **kwargs):
                kwargs.pop("evaluate", None)
                return factory(*args, evaluate=False, **kwargs)

            return build

        local.update(
            {
                "Equality": unevaluated(Equality),
                "Add": unevaluated(Add),
                "Mul": unevaluated(Mul),
                "Pow": unevaluated(Pow),
            }
        )
        expression = parse_expr(
            obligation.conclusion_expression,
            local_dict=local,
            transformations=standard_transformations,
            evaluate=False,
        )
        if isinstance(expression, Relational) and expression.rel_op == "==":
            residual = expression.lhs - expression.rhs
        else:
            residual = expression
        symbols = sorted(residual.free_symbols, key=str)
        if not symbols:
            return (
                BackendResult.unknown,
                None,
                [
                    ParseDiagnostic(
                        code="MATH_NUMERIC_NO_VARIABLES",
                        message="numeric sampling cannot establish a general proof",
                        severity="warning",
                    )
                ],
            )
        sampled_symbols = symbols[:4]
        fixed_substitutions = {symbol: 1 for symbol in symbols[4:]}
        sampled_residual = residual.subs(fixed_substitutions)
        evaluator = lambdify(sampled_symbols, sampled_residual, modules=["mpmath", "math"])
        valid_samples = 0
        with mpmath.workdps(self._precision_digits):
            sample_points = itertools.product(self._sample_values, repeat=len(sampled_symbols))
            for values in sample_points:
                substitutions = fixed_substitutions | dict(
                    zip(sampled_symbols, values, strict=True)
                )
                try:
                    value = evaluator(*values)
                    if abs(value) > mpmath.power(10, -self._precision_digits):
                        return (
                            BackendResult.disproved,
                            {name.name: str(substitutions[name]) for name in symbols}
                            | {"difference": srepr(simplify(residual.subs(substitutions)))},
                            [],
                        )
                    valid_samples += 1
                except (ArithmeticError, TypeError, ValueError, ZeroDivisionError, OverflowError):
                    continue
        if valid_samples == 0:
            return (
                BackendResult.unknown,
                None,
                [
                    ParseDiagnostic(
                        code="MATH_NUMERIC_NO_VALID_SAMPLES",
                        message="all deterministic samples were outside the evaluable domain",
                        severity="warning",
                    )
                ],
            )
        return (
            BackendResult.unknown,
            None,
            [
                ParseDiagnostic(
                    code="MATH_NUMERIC_NOT_A_PROOF",
                    message="finite numerical samples cannot establish a universal identity",
                    severity="warning",
                )
            ],
        )

    @staticmethod
    def _normalized_input(obligation: MathObligation) -> str:
        return "\n".join(
            (
                f"kind={obligation.kind.value}",
                f"assumptions={obligation.assumption_expressions}",
                f"conclusion={obligation.conclusion_expression}",
            )
        )
