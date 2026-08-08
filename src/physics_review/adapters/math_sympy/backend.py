import hashlib
import time
from datetime import datetime, timezone

from sympy import Add, Eq, Function, Mul, Pow, Symbol, simplify
from sympy.core.relational import Equality, Relational
from sympy.parsing.sympy_parser import parse_expr, standard_transformations
from sympy.printing.repr import srepr

from physics_review.contracts.math import ParseDiagnostic
from physics_review.contracts.review import BackendEvidence, BackendIdentity, BackendResult
from physics_review.contracts.verification import MathObligation, ObligationKind


class SympyMathBackend:
    def __init__(self, *, version: str = "1.14.0", adapter_version: str = "0.1.0") -> None:
        self._identity = BackendIdentity(
            name="sympy",
            version=version,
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
            result, conditions, counterexample, diagnostics = self._verify(obligation)
        except TimeoutError as exc:
            result, conditions, counterexample = BackendResult.timeout, [], None
            diagnostics = [ParseDiagnostic(code="MATH_TIMEOUT", message=str(exc), severity="error")]
        except Exception as exc:
            result, conditions, counterexample = BackendResult.error, [], None
            diagnostics = [
                ParseDiagnostic(code="MATH_BACKEND_ERROR", message=str(exc), severity="error")
            ]
        return BackendEvidence(
            id=evidence_id,
            obligation_id=obligation.id,
            document_id=obligation.document_id,
            backend=self.identity,
            result=result,
            normalized_input=normalized_input,
            generated_condition_expressions=conditions,
            counterexample=counterexample,
            source_refs=list(obligation.source_refs),
            diagnostics=diagnostics,
            duration_ms=max(0, int((time.perf_counter() - started) * 1000)),
            created_at=datetime.now(timezone.utc),
        )

    def _verify(self, obligation: MathObligation):
        local = {
            declaration.name: Symbol(declaration.name)
            for declaration in obligation.symbol_declarations
        }
        assumptions = [self._parse(item, local) for item in obligation.assumption_expressions]
        premises = [self._parse(item, local) for item in obligation.premise_expressions]
        conclusion = self._parse(obligation.conclusion_expression, local)
        conditions = sorted(
            {
                condition
                for expression in [*premises, *assumptions, conclusion]
                for condition in self._domain_conditions(expression, local)
            }
        )
        if obligation.kind == ObligationKind.equality:
            return self._verify_equality(premises, assumptions, conclusion, conditions)
        if obligation.kind == ObligationKind.implication:
            return self._verify_implication(premises, assumptions, conclusion, conditions)
        if obligation.kind == ObligationKind.derivative:
            return self._verify_derivative(premises, assumptions, conclusion, conditions)
        if obligation.kind == ObligationKind.antiderivative:
            return self._verify_antiderivative(premises, assumptions, conclusion, conditions)
        if obligation.kind == ObligationKind.substitution:
            return self._verify_equality(premises, assumptions, conclusion, conditions)
        raise ValueError(f"unsupported obligation kind for SymPy backend: {obligation.kind.value}")

    @staticmethod
    def _parse(expression: str, local: dict[str, Symbol]):
        def unevaluated(factory):
            def build(*args, **kwargs):
                kwargs.pop("evaluate", None)
                return factory(*args, evaluate=False, **kwargs)

            return build

        local = {
            **local,
            "Equality": unevaluated(Equality),
            "Add": unevaluated(Add),
            "Mul": unevaluated(Mul),
            "Pow": unevaluated(Pow),
        }
        return parse_expr(
            expression, local_dict=local, transformations=standard_transformations, evaluate=False
        )

    def _verify_equality(self, premises, assumptions, conclusion, conditions):
        if isinstance(conclusion, Relational) and conclusion.rel_op == "==":
            difference = self._apply_premises(
                simplify(conclusion.lhs - conclusion.rhs),
                [*premises, *assumptions],
            )
        else:
            difference = simplify(conclusion)
        if difference == 0:
            return BackendResult.proved, conditions, None, []
        return BackendResult.disproved, conditions, {"difference": srepr(difference)}, []

    def _verify_implication(self, premises, assumptions, conclusion, conditions):
        all_assumptions = assumptions + premises
        if isinstance(conclusion, Relational) and conclusion.rel_op == "==":
            target = self._apply_premises(
                simplify(conclusion.lhs - conclusion.rhs),
                all_assumptions,
            )
            if target == 0:
                return BackendResult.proved, conditions, None, []
        if all_assumptions and isinstance(conclusion, Relational):
            return (
                BackendResult.unknown,
                conditions,
                None,
                [
                    ParseDiagnostic(
                        code="MATH_SYMBOLIC_IMPLICATION_UNKNOWN",
                        message="general implication requires a proof procedure beyond simplification",
                        severity="warning",
                    )
                ],
            )
        return BackendResult.disproved, conditions, {"reason": "conclusion is not an identity"}, []

    def _verify_derivative(self, premises, assumptions, conclusion, conditions):
        if not isinstance(conclusion, Eq):
            return (
                BackendResult.error,
                conditions,
                None,
                [
                    ParseDiagnostic(
                        code="MATH_DERIVATIVE_FORMAT",
                        message="derivative obligation conclusion must be Eq(left, right)",
                        severity="error",
                    )
                ],
            )
        return self._verify_equality(premises, assumptions, conclusion, conditions)

    def _verify_antiderivative(self, premises, assumptions, conclusion, conditions):
        return self._verify_equality(premises, assumptions, conclusion, conditions)

    @staticmethod
    def _domain_conditions(expression, local):
        conditions: list[str] = []
        targets = list(expression.args) if isinstance(expression, Relational) else [expression]
        for target in targets:
            for denominator in target.as_numer_denom()[1].as_ordered_factors():
                if denominator != 1:
                    conditions.append(f"Ne({srepr(denominator)}, 0)")
            for power in target.atoms(Pow):
                if power.exp.is_Rational and power.exp.q % 2 == 0:
                    conditions.append(f"Ge({srepr(power.base)}, 0)")
            for function in target.atoms(Function):
                function_name = getattr(getattr(function, "func", None), "__name__", "")
                if function_name in {"log", "ln"} and function.args:
                    conditions.append(f"Gt({srepr(function.args[0])}, 0)")
                if function_name == "Inverse" and function.args:
                    conditions.append(f"Ne(Det({srepr(function.args[0])}), 0)")
        return sorted(set(conditions))

    @staticmethod
    def _apply_premises(expression, premises):
        substitutions = {}
        for premise in premises:
            if not isinstance(premise, Relational) or premise.rel_op != "==":
                continue
            left, right = premise.lhs, premise.rhs
            if isinstance(left, Symbol) and left not in right.free_symbols:
                substitutions[left] = right
            elif isinstance(right, Symbol) and right not in left.free_symbols:
                substitutions[right] = left
        result = expression
        for _ in range(len(substitutions) + 1):
            updated = simplify(result.subs(substitutions, simultaneous=False))
            if updated == result:
                break
            result = updated
        return result

    @staticmethod
    def _normalized_input(obligation: MathObligation) -> str:
        return "\n".join(
            [
                f"kind={obligation.kind.value}",
                f"premises={obligation.premise_expressions}",
                f"assumptions={obligation.assumption_expressions}",
                f"conclusion={obligation.conclusion_expression}",
            ]
        )
