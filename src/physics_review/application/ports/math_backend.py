from typing import Any, Protocol

from physics_review.contracts.review import BackendEvidence, BackendIdentity


class MathObligationLike(Protocol):
    id: str


class MathBackend(Protocol):
    @property
    def identity(self) -> BackendIdentity: ...

    def verify(self, obligation: Any) -> BackendEvidence: ...
