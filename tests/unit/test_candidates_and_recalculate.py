from datetime import datetime, timezone

import pytest

from physics_review.adapters.persistence_memory import InMemoryReviewRepository
from physics_review.application.generate_candidates import GenerateCandidates
from physics_review.application.recalculate_statuses import RecalculateStatuses
from physics_review.contracts.common import ReviewState, ReviewStatus, SourceSpan
from physics_review.contracts.document import DocumentSnapshot
from physics_review.contracts.review import (
    BackendEvidence,
    BackendIdentity,
    BackendResult,
    Candidate,
    CandidateKind,
    CandidateRequest,
    DependencyEdge,
    SourceExcerpt,
)
from physics_review.domain.graph import DependencyGraphRules
from physics_review.domain.status import ConservativeStatusEngine


def state(
    mathematical: ReviewStatus, physical: ReviewStatus = ReviewStatus.unverified
) -> ReviewState:
    return ReviewState(
        fidelity=ReviewStatus.verified,
        mathematical=mathematical,
        physical=physical,
    )


def span(document_id: str, start: int, end: int) -> SourceSpan:
    return SourceSpan(
        document_id=document_id,
        start_offset=start,
        end_offset=end,
        start_line=1,
        start_column=start + 1,
        end_line=1,
        end_column=end + 1,
    )


def test_candidate_generation_validates_source_and_keeps_candidate_status() -> None:
    document = DocumentSnapshot(
        id="DOC-1",
        source_name="sample.md",
        encoding="utf-8",
        byte_sha256="a" * 64,
        text_sha256="b" * 64,
        imported_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    repository = InMemoryReviewRepository()
    repository.save_import(
        type("Aggregate", (), {"document": document, "blocks": [], "formulas": []})()
    )
    request = CandidateRequest(
        document_id="DOC-1",
        excerpts=[SourceExcerpt(span=span("DOC-1", 0, 10), text="x != 0")],
        prompt_version="prompt-v1",
    )

    class Provider:
        def propose(self, request):
            return [
                Candidate(
                    id="CAND-1",
                    kind=CandidateKind.condition,
                    source_spans=[span("DOC-1", 0, 5)],
                    statement="x must be nonzero",
                    affected_object_ids=["EQ-1"],
                )
            ]

    candidates = GenerateCandidates(Provider(), repository).execute(request)

    assert candidates[0].status == "candidate"
    assert repository.get_snapshot("DOC-1").candidates == candidates


def test_candidate_without_source_is_rejected() -> None:
    request = CandidateRequest(document_id="DOC-1", prompt_version="prompt-v1")

    class Provider:
        def propose(self, request):
            return [
                Candidate(
                    id="CAND-1",
                    kind=CandidateKind.condition,
                    source_spans=[span("DOC-1", 0, 1)],
                    statement="condition",
                    affected_object_ids=["EQ-1"],
                )
            ]

    with pytest.raises(ValueError, match="AI_NO_SOURCE_EXCERPT"):
        GenerateCandidates(Provider(), InMemoryReviewRepository()).execute(request)


def test_recalculate_statuses_only_returns_affected_objects_and_preserves_dimensions() -> None:
    graph = DependencyGraphRules(scope_parents={"document": None})
    edges = [
        DependencyEdge(
            id="E-1",
            from_ref="P",
            to_ref="C",
            relation="depends-on",
            scope_ref="document",
            source="human",
        )
    ]
    graph.validate(["P", "C", "U"], edges)
    evidence = BackendEvidence(
        id="EVID-1",
        obligation_id="OB-1",
        backend=BackendIdentity(name="test", version="1", adapter_version="1"),
        result=BackendResult.proved,
        normalized_input="x=x",
        duration_ms=1,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )

    results = RecalculateStatuses(graph, ConservativeStatusEngine()).execute(
        states={
            "P": state(ReviewStatus.verified),
            "C": state(ReviewStatus.unverified),
            "U": state(ReviewStatus.refuted),
        },
        evidence_by_object={"P": [evidence], "C": [evidence]},
        changed_object_ids=["P"],
        edges=edges,
    )

    assert set(results) == {"P", "C"}
    assert results["C"].state.mathematical == ReviewStatus.verified
    assert results["C"].state.fidelity == ReviewStatus.verified
    assert results["C"].state.physical == ReviewStatus.unverified
