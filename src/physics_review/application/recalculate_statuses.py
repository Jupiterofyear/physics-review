from collections.abc import Mapping, Sequence

from physics_review.application.ports.reasoning import DependencyGraph
from physics_review.application.ports.status import StatusEngine
from physics_review.contracts.common import ReviewState
from physics_review.contracts.reasoning import StatusEvaluationRequest, StatusEvaluationResult
from physics_review.contracts.review import BackendEvidence, DependencyEdge
from physics_review.contracts.verification import DimensionalEvidence


class RecalculateStatuses:
    def __init__(self, graph: DependencyGraph, status_engine: StatusEngine) -> None:
        self._graph = graph
        self._status_engine = status_engine

    def execute(
        self,
        *,
        states: Mapping[str, ReviewState],
        evidence_by_object: Mapping[str, Sequence[BackendEvidence]] | None = None,
        dimensional_evidence_by_object: Mapping[str, Sequence[DimensionalEvidence]] | None = None,
        active_condition_ids_by_object: Mapping[str, Sequence[str]] | None = None,
        changed_object_ids: Sequence[str] = (),
        edges: Sequence[DependencyEdge] = (),
        preserve_object_ids: Sequence[str] = (),
    ) -> dict[str, StatusEvaluationResult]:
        evidence_by_object = evidence_by_object or {}
        dimensional_evidence_by_object = dimensional_evidence_by_object or {}
        active_condition_ids_by_object = active_condition_ids_by_object or {}
        affected = set(states)
        if changed_object_ids:
            affected = set()
            for object_id in changed_object_ids:
                affected.update(self._graph.affected_by(object_id))
        results: dict[str, StatusEvaluationResult] = {}
        current_states = dict(states)
        preserved = set(preserve_object_ids)
        for object_id in self._ordered_subset(affected):
            if object_id in preserved:
                result = StatusEvaluationResult(
                    object_id=object_id,
                    state=current_states[object_id],
                )
                results[object_id] = result
                continue
            prerequisites = self._prerequisites(object_id, edges, current_states)
            result = self._status_engine.evaluate(
                StatusEvaluationRequest(
                    object_id=object_id,
                    current_state=current_states[object_id],
                    prerequisite_states=prerequisites,
                    evidence=list(evidence_by_object.get(object_id, ())),
                    active_condition_ids=list(active_condition_ids_by_object.get(object_id, ())),
                    dimensional_evidence=list(dimensional_evidence_by_object.get(object_id, ())),
                )
            )
            results[object_id] = result
            current_states[object_id] = result.state
        return results

    def _ordered_subset(self, affected: set[str]) -> list[str]:
        try:
            return [item for item in self._graph.topological_order() if item in affected]
        except ValueError:
            return sorted(affected)

    @staticmethod
    def _prerequisites(
        object_id: str,
        edges: Sequence[DependencyEdge],
        states: Mapping[str, ReviewState],
    ) -> dict[str, ReviewState]:
        return {
            edge.from_ref: states[edge.from_ref]
            for edge in edges
            if edge.to_ref == object_id and edge.from_ref in states
        }
