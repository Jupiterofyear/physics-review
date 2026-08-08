from physics_review.contracts.formalization import FormalizationCandidateSet, FormalizationRequest
from physics_review.contracts.review import Candidate, CandidateRequest


class DisabledCandidateProvider:
    @property
    def enabled(self) -> bool:
        return False

    def propose(self, request: CandidateRequest) -> list[Candidate]:
        return []


class DisabledFormalizationProvider:
    @property
    def enabled(self) -> bool:
        return False

    def propose(self, request: FormalizationRequest) -> FormalizationCandidateSet:
        raise RuntimeError("AI_DISABLED: configure DEEPSEEK_API_KEY and AI_ENABLED=1")
