from physics_review.application.ports.candidate_provider import CandidateProvider
from physics_review.application.ports.repository import ReviewRepository
from physics_review.contracts.review import Candidate, CandidateRequest
from physics_review.domain.candidates import CandidateValidationRules


class GenerateCandidates:
    def __init__(
        self,
        provider: CandidateProvider,
        repository: ReviewRepository,
        validator: CandidateValidationRules | None = None,
    ) -> None:
        self._provider = provider
        self._repository = repository
        self._validator = validator or CandidateValidationRules()

    def execute(self, request: CandidateRequest) -> list[Candidate]:
        if not getattr(self._provider, "enabled", True):
            raise RuntimeError("AI_DISABLED: configure DEEPSEEK_API_KEY and AI_ENABLED=1")
        candidates = self._provider.propose(request)
        valid = self._validator.validate(request, candidates)
        self._repository.append_candidates(request.document_id, valid)
        return valid
