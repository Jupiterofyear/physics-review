from collections.abc import Sequence
from typing import cast

from physics_review.application.ports.math_backend import MathBackend
from physics_review.application.ports.repository import ReviewRepository
from physics_review.application.ports.status import StatusEngine
from physics_review.application.verify_obligation import VerifyObligation
from physics_review.contracts.common import ReviewState
from physics_review.contracts.reasoning import StatusEvaluationRequest, StatusEvaluationResult
from physics_review.contracts.review import BackendEvidence
from physics_review.contracts.verification import MathObligation


class VerifyDerivation:
    def __init__(
        self,
        backends: Sequence[MathBackend],
        repository: ReviewRepository,
        status_engine: StatusEngine,
    ) -> None:
        self._verify_obligation = VerifyObligation(backends, repository)
        self._status_engine = status_engine

    def execute(
        self,
        *,
        object_id: str,
        obligation: MathObligation,
        current_state: ReviewState,
        prerequisite_states: dict[str, ReviewState] | None = None,
        active_condition_ids: list[str] | None = None,
    ) -> tuple[list[BackendEvidence], StatusEvaluationResult]:
        evidence = self._verify_obligation.execute(obligation)
        result = self._status_engine.evaluate(
            StatusEvaluationRequest(
                object_id=object_id,
                current_state=current_state,
                prerequisite_states=prerequisite_states or {},
                evidence=cast(list[object], evidence),
                active_condition_ids=active_condition_ids or [],
            )
        )
        return evidence, result
