from typing import Protocol

from physics_review.contracts.review import Candidate, CandidateRequest


class CandidateProvider(Protocol):
    @property
    def enabled(self) -> bool: ...

    def propose(self, request: CandidateRequest) -> list[Candidate]: ...
