from collections.abc import Sequence

from physics_review.application.ports.reasoning import DependencyGraph
from physics_review.application.ports.repository import ReviewRepository
from physics_review.contracts.review import ReviewGraphAggregate
from physics_review.domain.reasoning import ReasoningStructureRules


class BuildReview:
    def __init__(self, graph: DependencyGraph, repository: ReviewRepository) -> None:
        self._graph = graph
        self._repository = repository

    def execute(
        self,
        aggregate: ReviewGraphAggregate,
        *,
        additional_node_ids: Sequence[str] = (),
    ) -> ReviewGraphAggregate:
        self.validate(aggregate, additional_node_ids=additional_node_ids)
        self._repository.save_review_graph(aggregate)
        return aggregate

    def validate(
        self,
        aggregate: ReviewGraphAggregate,
        *,
        additional_node_ids: Sequence[str] = (),
    ) -> None:
        nodes = {
            *(expression.formula_id for expression in aggregate.expressions),
            *additional_node_ids,
            *(condition.id for condition in aggregate.conditions),
            *(derivation.id for derivation in aggregate.derivations),
            *aggregate.conclusion_ids,
            *(edge.from_ref for edge in aggregate.edges),
            *(edge.to_ref for edge in aggregate.edges),
            *(
                premise
                for derivation in aggregate.derivations
                for premise in derivation.premise_refs
            ),
            *(
                condition
                for derivation in aggregate.derivations
                for condition in derivation.condition_refs
            ),
            *(branch for derivation in aggregate.derivations for branch in derivation.branch_refs),
        }
        known_refs = {
            *(expression.formula_id for expression in aggregate.expressions),
            *(condition.id for condition in aggregate.conditions),
            *(derivation.id for derivation in aggregate.derivations),
            *aggregate.conclusion_ids,
            *(
                evidence
                for derivation in aggregate.derivations
                for evidence in derivation.evidence_ids
            ),
        }
        reasoning_issues = [
            issue
            for derivation in aggregate.derivations
            for issue in ReasoningStructureRules().validate(derivation, sorted(known_refs))
        ]
        if any(issue.severity == "error" for issue in reasoning_issues):
            codes = ", ".join(issue.code for issue in reasoning_issues if issue.severity == "error")
            raise ValueError(f"REASONING_INVALID: {codes}")
        scope_parents = aggregate.scope_parents or {"document": None}
        for condition in aggregate.conditions:
            if condition.scope_ref not in scope_parents and condition.scope_ref not in nodes:
                raise ValueError(f"GRAPH_UNKNOWN_SCOPE: {condition.id}:{condition.scope_ref}")
            if condition.scope_kind.value == "step" and condition.scope_ref not in {
                item.id for item in aggregate.derivations
            }:
                raise ValueError(f"GRAPH_INVALID_CONDITION_SCOPE: {condition.id}")
            if condition.scope_kind.value == "branch" and condition.scope_ref not in scope_parents:
                raise ValueError(f"GRAPH_INVALID_BRANCH_SCOPE: {condition.id}")
        graph = self._graph
        if hasattr(graph, "with_scope_parents"):
            graph = graph.with_scope_parents(scope_parents)
        report = graph.validate(sorted(nodes), aggregate.edges)
        if not report.valid:
            codes = ", ".join(issue.code for issue in report.issues if issue.severity == "error")
            raise ValueError(f"GRAPH_INVALID: {codes}")
