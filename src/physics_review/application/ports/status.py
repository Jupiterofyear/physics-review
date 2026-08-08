from typing import Protocol

from physics_review.contracts.reasoning import StatusEvaluationRequest, StatusEvaluationResult


class StatusEngine(Protocol):
    def evaluate(self, request: StatusEvaluationRequest) -> StatusEvaluationResult: ...
