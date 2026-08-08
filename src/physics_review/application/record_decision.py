from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from physics_review.application.ports.repository import ReviewRepository
from physics_review.contracts.common import ReviewStatus
from physics_review.contracts.review import HumanDecision, ReviewGraphAggregate


class RecordDecision:
    def __init__(self, repository: ReviewRepository, *, recalculate=None) -> None:
        self._repository = repository
        self._recalculate = recalculate

    def execute(
        self,
        *,
        question_id: str,
        selected_option_ids: list[str],
        actor: str,
        free_text: str | None = None,
        supersedes_decision_id: str | None = None,
        object_id: str | None = None,
        selected_status: ReviewStatus | None = None,
        document_id: str | None = None,
        candidate_id: str | None = None,
        candidate_action: Literal["accept", "reject"] | None = None,
    ) -> HumanDecision:
        decision = HumanDecision(
            id=f"DEC-{uuid4().hex}",
            question_id=question_id,
            selected_option_ids=selected_option_ids,
            free_text=free_text,
            actor=actor,
            decided_at=datetime.now(timezone.utc),
            supersedes_decision_id=supersedes_decision_id,
            object_id=object_id,
            selected_status=selected_status,
            document_id=document_id,
            candidate_id=candidate_id,
            candidate_action=candidate_action,
        )
        if document_id is not None:
            snapshot = self._repository.get_snapshot(document_id)
            if snapshot.questions and question_id not in {item.id for item in snapshot.questions}:
                raise ValueError(f"DECISION_UNKNOWN_QUESTION: {question_id}")
            if object_id is not None:
                known_objects = {
                    *(item.id for item in snapshot.formulas),
                    *(item.id for item in snapshot.conditions),
                    *(item.id for item in snapshot.derivations),
                    *snapshot.conclusion_ids,
                }
                if object_id not in known_objects:
                    raise ValueError(f"DECISION_UNKNOWN_OBJECT: {object_id}")
            if candidate_action is not None:
                if candidate_id is None:
                    raise ValueError("DECISION_CANDIDATE_REQUIRED: candidate_id is required")
                if candidate_id not in {item.id for item in snapshot.candidates}:
                    raise ValueError(f"DECISION_UNKNOWN_CANDIDATE: {candidate_id}")
        elif candidate_action is not None and candidate_id is None:
            raise ValueError("DECISION_CANDIDATE_REQUIRED: candidate_id is required")
        self._repository.append_decision(decision)
        if object_id is not None and selected_status is not None:
            if document_id is None:
                raise ValueError(
                    "DECISION_DOCUMENT_REQUIRED: document_id is required for status decisions"
                )
            snapshot = self._repository.get_snapshot(document_id)
            graph = ReviewGraphAggregate(
                document_id=snapshot.document.id,
                conditions=snapshot.conditions,
                derivations=snapshot.derivations,
                conclusion_ids=snapshot.conclusion_ids,
                edges=snapshot.edges,
                questions=snapshot.questions,
                unresolved_issue_ids=snapshot.unresolved_issue_ids,
                expressions=snapshot.expressions,
                symbol_declarations=snapshot.symbol_declarations,
                scope_parents=snapshot.scope_parents or {"document": None},
                status_results=snapshot.status_results,
            )
            conditions = [
                item.model_copy(update={"status": selected_status})
                if item.id == object_id
                else item
                for item in graph.conditions
            ]
            derivations = [
                item.model_copy(
                    update={
                        "state": item.state.model_copy(update={"mathematical": selected_status})
                    }
                )
                if item.id == object_id
                else item
                for item in graph.derivations
            ]
            updated_graph = graph.model_copy(
                update={"conditions": conditions, "derivations": derivations}
            )
            self._repository.save_review_graph(updated_graph)
            if self._recalculate is not None:
                self._recalculate.execute(document_id, changed_object_ids=[object_id])
        return decision
