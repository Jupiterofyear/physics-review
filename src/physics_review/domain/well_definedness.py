from collections.abc import Iterable

from physics_review.domain.math_ir import (
    ExpressionResult,
    FormulaResult,
    MathIRNormalizer,
    Obligation,
)
from physics_review.domain.versioning import canonical_json


class WellDefinednessAnalyzer:
    """Collect and match partial-operation obligations deterministically."""

    def collect(self, result: ExpressionResult | FormulaResult) -> tuple[Obligation, ...]:
        return result.obligations

    def unresolved(
        self,
        result: ExpressionResult | FormulaResult,
        confirmed_predicates: Iterable[dict] = (),
    ) -> tuple[Obligation, ...]:
        available = {
            canonical_json(MathIRNormalizer().normalize_formula(item))
            for item in confirmed_predicates
        }
        return tuple(
            item
            for item in result.obligations
            if canonical_json(MathIRNormalizer().normalize_formula(item.predicate_ir))
            not in available
        )


def collect_well_definedness(
    result: ExpressionResult | FormulaResult,
    confirmed_predicates: Iterable[dict] = (),
) -> tuple[Obligation, ...]:
    return WellDefinednessAnalyzer().unresolved(result, confirmed_predicates)


__all__ = ["Obligation", "WellDefinednessAnalyzer", "collect_well_definedness"]
