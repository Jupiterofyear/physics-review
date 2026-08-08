from __future__ import annotations

from dataclasses import dataclass, replace

from physics_review.contracts.formalization import FormalPropositionCandidate
from physics_review.domain.math_ir import CompiledProposition


@dataclass(frozen=True)
class ProofTaskSpec:
    """A deterministic proof-task expansion before Lean emission."""

    suffix: str
    task_kind: str
    proposition_id: str
    compiled: CompiledProposition
    theorem_name: str | None = None
    diagnostics: tuple[str, ...] = ()


class ProofTaskTemplates:
    """Expand logic-block kinds without inspecting source text or formula names."""

    def build(
        self,
        kind: str,
        proposition: FormalPropositionCandidate | CompiledProposition,
        compiled: CompiledProposition,
        *,
        block=None,
    ) -> list[ProofTaskSpec]:
        if kind == "branching":
            branch_goals = compiled.branch_goals
            if not branch_goals:
                return []
            has_explicit_conclusions = bool(compiled.branch_cases) and all(
                item.conclusion is not None for item in compiled.branch_cases
            )
            missing_conclusion_diagnostic = (
                () if has_explicit_conclusions else ("PROOF_BRANCH_CONCLUSION_METADATA_MISSING",)
            )
            specs = [
                ProofTaskSpec(
                    "coverage",
                    "branch-coverage",
                    proposition.proposition_id,
                    compiled,
                    diagnostics=missing_conclusion_diagnostic,
                )
            ]
            for index, branch in enumerate(compiled.branch_cases):
                if branch.conclusion is None:
                    continue
                specs.append(
                    ProofTaskSpec(
                        f"branch-{index}",
                        "branch-conclusion",
                        proposition.proposition_id,
                        replace(
                            compiled,
                            hypotheses=compiled.hypotheses
                            + ((f"branch_{index}", branch.condition),),
                            goal=branch.conclusion,
                            branch_goals=(),
                            branch_cases=(),
                        ),
                    )
                )
            if bool(getattr(block, "mutually_exclusive", False)):
                for left_index, left in enumerate(branch_goals):
                    for right_index in range(left_index + 1, len(branch_goals)):
                        right = branch_goals[right_index]
                        mutex_goal = f"¬(({left}) ∧ ({right}))"
                        specs.append(
                            ProofTaskSpec(
                                f"mutex-{left_index}-{right_index}",
                                "branch-exclusivity",
                                proposition.proposition_id,
                                replace(compiled, goal=mutex_goal, branch_goals=()),
                                diagnostics=missing_conclusion_diagnostic,
                            )
                        )
            return specs
        if kind == "contradiction":
            return [
                ProofTaskSpec(
                    "contradiction", "contradiction", proposition.proposition_id, compiled
                )
            ]
        if kind in {"equivalence", "model-replacement"}:
            return [ProofTaskSpec("equivalence", kind, proposition.proposition_id, compiled)]
        if kind == "approximation":
            return [ProofTaskSpec("approximation", kind, proposition.proposition_id, compiled)]
        if kind == "numeric-estimate":
            return [ProofTaskSpec("numeric", kind, proposition.proposition_id, compiled)]
        if kind in {"linear", "parallel", "lemma"}:
            return [ProofTaskSpec("main", kind, proposition.proposition_id, compiled)]
        return [ProofTaskSpec("main", kind, proposition.proposition_id, compiled)]


def compile_task_specs(
    block,
    proposition,
    obligations=(),
) -> list[ProofTaskSpec]:
    """Compile a logic block into typed task specs.

    The compiler uses the compact ``(kind, proposition, compiled)`` form for
    backward compatibility.  The documented application boundary uses a
    ``LogicBlockCandidate`` followed by a checked proposition and a list of
    obligations.  At that boundary the checked proposition may expose its
    compiled proposition as ``compiled`` or ``compiled_proposition``; accepting
    both names keeps the domain function independent of an application DTO.
    """
    if isinstance(block, str):
        kind = block
        compiled = obligations
    else:
        kind = block.kind.value
        if isinstance(proposition, CompiledProposition):
            compiled = proposition
        elif isinstance(obligations, CompiledProposition):
            compiled = obligations
        else:
            compiled = getattr(proposition, "compiled", None)
            if compiled is None:
                compiled = getattr(proposition, "compiled_proposition", None)
    if not isinstance(compiled, CompiledProposition):
        raise ValueError("PROOF_TASK_COMPILED_PROPOSITION_REQUIRED")
    proposition_for_id = proposition if hasattr(proposition, "proposition_id") else compiled
    return ProofTaskTemplates().build(kind, proposition_for_id, compiled, block=block)


__all__ = ["ProofTaskSpec", "ProofTaskTemplates", "compile_task_specs"]
