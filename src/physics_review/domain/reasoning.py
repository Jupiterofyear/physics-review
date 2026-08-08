from collections.abc import Mapping, Sequence

from physics_review.contracts.common import ReviewStatus
from physics_review.contracts.reasoning import Derivation, DerivationKind, GraphIssue
from physics_review.contracts.verification import MathObligation, ObligationKind


class ReasoningStructureRules:
    def validate(self, derivation: Derivation, known_refs: Sequence[str]) -> list[GraphIssue]:
        known = set(known_refs)
        issues: list[GraphIssue] = []
        references = [
            *derivation.premise_refs,
            *derivation.condition_refs,
            derivation.conclusion_ref,
            *derivation.branch_refs,
            *derivation.evidence_ids,
        ]
        for reference in references:
            if reference not in known:
                issues.append(
                    GraphIssue(
                        code="REASONING_UNKNOWN_REFERENCE",
                        message=f"derivation references unknown object: {reference}",
                        object_refs=[derivation.id, reference],
                        severity="error",
                    )
                )
        if derivation.kind == DerivationKind.cases and len(derivation.branch_refs) < 2:
            issues.append(
                GraphIssue(
                    code="REASONING_CASES_NEED_BRANCHES",
                    message="a cases derivation requires at least two explicit branches",
                    object_refs=[derivation.id],
                    severity="error",
                )
            )
        if derivation.kind != DerivationKind.cases and derivation.branch_refs:
            issues.append(
                GraphIssue(
                    code="REASONING_UNEXPECTED_BRANCHES",
                    message="only a cases derivation may declare classification branches",
                    object_refs=[derivation.id, *derivation.branch_refs],
                    severity="error",
                )
            )
        if (
            derivation.kind == DerivationKind.parallel_models
            and derivation.state.mathematical == ReviewStatus.verified
        ):
            issues.append(
                GraphIssue(
                    code="REASONING_PARALLEL_MODEL_NOT_EXHAUSTIVE",
                    message="parallel models cannot be treated as an exhaustive classification",
                    object_refs=[derivation.id],
                    severity="warning",
                )
            )
        return issues

    def branch_obligations(
        self,
        derivation: Derivation,
        branch_expressions: Mapping[str, str],
        *,
        branch_conclusions: Mapping[str, str] | None = None,
        assumptions: Sequence[str] = (),
        symbol_declarations=(),
        timeout_seconds: int = 10,
    ) -> list[MathObligation]:
        if derivation.kind != DerivationKind.cases:
            return []
        if any(branch not in branch_expressions for branch in derivation.branch_refs):
            raise ValueError("all cases branches require a formal expression")
        expressions = [branch_expressions[branch] for branch in derivation.branch_refs]
        obligations = [
            MathObligation(
                id=f"OB-{derivation.id}-coverage",
                kind=ObligationKind.branch_coverage,
                premise_expressions=list(assumptions),
                conclusion_expression=f"Or({', '.join(expressions)})",
                assumption_expressions=list(assumptions),
                symbol_declarations=list(symbol_declarations),
                source_refs=[derivation.id, *derivation.branch_refs],
                timeout_seconds=timeout_seconds,
            )
        ]
        if branch_conclusions:
            for branch in derivation.branch_refs:
                conclusion = branch_conclusions.get(branch)
                if conclusion is None:
                    continue
                obligations.append(
                    MathObligation(
                        id=f"OB-{derivation.id}-conclusion-{branch}",
                        kind=ObligationKind.implication,
                        premise_expressions=[*assumptions, branch_expressions[branch]],
                        conclusion_expression=conclusion,
                        assumption_expressions=[*assumptions, branch_expressions[branch]],
                        symbol_declarations=list(symbol_declarations),
                        source_refs=[derivation.id, branch],
                        timeout_seconds=timeout_seconds,
                    )
                )
        for index, left in enumerate(expressions):
            for right in expressions[index + 1 :]:
                obligations.append(
                    MathObligation(
                        id=f"OB-{derivation.id}-exclusive-{index}-{expressions.index(right)}",
                        kind=ObligationKind.branch_exclusivity,
                        premise_expressions=list(assumptions),
                        conclusion_expression=f"Not(And({left}, {right}))",
                        assumption_expressions=list(assumptions),
                        symbol_declarations=list(symbol_declarations),
                        source_refs=[derivation.id, *derivation.branch_refs],
                        timeout_seconds=timeout_seconds,
                    )
                )
        return obligations
