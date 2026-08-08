import hashlib
import time
from collections.abc import Sequence
from datetime import datetime, timezone

from physics_review.application.ports.math_backend import MathBackend
from physics_review.application.ports.repository import ReviewRepository
from physics_review.contracts.math import ParseDiagnostic
from physics_review.contracts.review import BackendEvidence, BackendResult
from physics_review.contracts.verification import DimensionalEvidence, MathObligation


class VerifyObligation:
    def __init__(
        self,
        backends: Sequence[MathBackend],
        repository: ReviewRepository,
    ) -> None:
        self._backends = list(backends)
        self._repository = repository

    def execute(self, obligation: MathObligation, *, persist: bool = True) -> list[BackendEvidence]:
        evidence_items: list[BackendEvidence] = []
        for backend in self._backends:
            started = time.perf_counter()
            try:
                evidence = backend.verify(obligation)
            except Exception as exc:
                normalized_input = VerifyDimensionalObligation._normalized_input(obligation)
                evidence = BackendEvidence(
                    id=f"EVID-{hashlib.sha256((backend.identity.name + normalized_input).encode()).hexdigest()[:24]}",
                    obligation_id=obligation.id,
                    document_id=obligation.document_id,
                    backend=backend.identity,
                    result=BackendResult.error,
                    normalized_input=normalized_input,
                    source_refs=list(obligation.source_refs),
                    diagnostics=[
                        ParseDiagnostic(
                            code="MATH_BACKEND_ERROR",
                            message=str(exc),
                            severity="error",
                        )
                    ],
                    duration_ms=max(0, int((time.perf_counter() - started) * 1000)),
                    created_at=datetime.now(timezone.utc),
                )
            if evidence.document_id is None and obligation.document_id is not None:
                evidence = evidence.model_copy(update={"document_id": obligation.document_id})
            if persist:
                self._repository.append_evidence(evidence)
            evidence_items.append(evidence)
        return evidence_items


class VerifyDimensionalObligation:
    def __init__(self, backend, repository: ReviewRepository) -> None:
        self._backend = backend
        self._repository = repository

    def execute(self, obligation: MathObligation, *, persist: bool = True) -> DimensionalEvidence:
        evidence = self._backend.verify_obligation(obligation)
        if persist:
            self._repository.append_dimensional_evidence(evidence)
        return evidence

    @staticmethod
    def _normalized_input(obligation: MathObligation) -> str:
        return "\n".join(
            (
                f"kind={obligation.kind.value}",
                f"premises={obligation.premise_expressions}",
                f"assumptions={obligation.assumption_expressions}",
                f"conclusion={obligation.conclusion_expression}",
            )
        )
