from typing import Protocol

from physics_review.contracts.formalization import FormalizationCandidateSet, FormalizationRequest


class FormalizationProvider(Protocol):
    @property
    def enabled(self) -> bool: ...

    def propose(self, request: FormalizationRequest) -> FormalizationCandidateSet: ...
