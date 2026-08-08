from datetime import datetime, timezone

from physics_review.contracts.common import ReviewState, ReviewStatus
from physics_review.contracts.reasoning import StatusEvaluationRequest
from physics_review.contracts.review import BackendEvidence, BackendIdentity, BackendResult
from physics_review.domain.status import ConservativeStatusEngine


def state(status: ReviewStatus) -> ReviewState:
    return ReviewState(
        fidelity=ReviewStatus.unverified, mathematical=status, physical=ReviewStatus.unverified
    )


def evidence(
    result: BackendResult, obligation_id: str = "OB-1", conditions: list[str] | None = None
) -> BackendEvidence:
    return BackendEvidence(
        id=f"EVID-{obligation_id}-{result.value}",
        obligation_id=obligation_id,
        backend=BackendIdentity(name="test", version="1", adapter_version="1"),
        result=result,
        normalized_input="x=x",
        generated_condition_expressions=conditions or [],
        duration_ms=1,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )


def request(current: ReviewState, *, prerequisites=None, evidence_items=None, conditions=None):
    return StatusEvaluationRequest(
        object_id="C-1",
        current_state=current,
        prerequisite_states=prerequisites or {},
        evidence=evidence_items or [],
        active_condition_ids=conditions or [],
    )


def test_status_requires_prerequisites_and_proof() -> None:
    result = ConservativeStatusEngine().evaluate(
        request(
            state(ReviewStatus.unverified),
            prerequisites={"P-1": state(ReviewStatus.unverified)},
            evidence_items=[evidence(BackendResult.proved)],
        )
    )

    assert result.state.mathematical == ReviewStatus.unverified
    assert result.reasons[0].code == "STATUS_PREREQUISITE_BLOCKED"


def test_status_propagates_refutation_and_backend_conflict() -> None:
    engine = ConservativeStatusEngine()
    refuted = engine.evaluate(
        request(state(ReviewStatus.unverified), evidence_items=[evidence(BackendResult.disproved)])
    )
    conflict = engine.evaluate(
        request(
            state(ReviewStatus.unverified),
            evidence_items=[
                evidence(BackendResult.proved),
                evidence(BackendResult.disproved, "OB-2"),
            ],
        )
    )

    assert refuted.state.mathematical == ReviewStatus.refuted
    assert conflict.state.mathematical == ReviewStatus.backend_conflict


def test_status_requires_generated_conditions_to_be_active() -> None:
    result = ConservativeStatusEngine().evaluate(
        request(
            state(ReviewStatus.unverified),
            evidence_items=[evidence(BackendResult.proved, conditions=["Ne(x, 0)"])],
        )
    )

    assert result.state.mathematical == ReviewStatus.unverified
    assert result.reasons[0].code == "STATUS_CONDITIONS_UNCONFIRMED"


def test_status_can_be_verified_after_conditions_and_proof_are_present() -> None:
    result = ConservativeStatusEngine().evaluate(
        request(
            state(ReviewStatus.unverified),
            evidence_items=[evidence(BackendResult.proved, conditions=["Ne(x, 0)"])],
            conditions=["COND-1"],
        )
    )

    assert result.state.mathematical == ReviewStatus.verified
