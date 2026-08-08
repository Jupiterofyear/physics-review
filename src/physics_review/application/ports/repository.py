from typing import Protocol

from physics_review.contracts.annotation import AnnotatedArtifact
from physics_review.contracts.document import ImportedDocumentAggregate
from physics_review.contracts.formalization import (
    CandidateValidationReport,
    ConfirmedFormalization,
    FormalizationCandidateSet,
    HumanSemanticDecision,
    ReviewCard,
)
from physics_review.contracts.math import ParsedExpression
from physics_review.contracts.proof import ProofEvidence, ProofTask
from physics_review.contracts.reasoning import StatusEvaluationResult
from physics_review.contracts.review import (
    BackendEvidence,
    Candidate,
    HumanDecision,
    ReviewGraphAggregate,
    ReviewRunMetadata,
    ReviewSnapshot,
)
from physics_review.contracts.source import SourceIndex
from physics_review.contracts.verification import DimensionalEvidence


class ReviewRepository(Protocol):
    def save_import(self, aggregate: ImportedDocumentAggregate) -> None: ...

    def append_evidence(self, evidence: BackendEvidence) -> None: ...

    def append_dimensional_evidence(self, evidence: DimensionalEvidence) -> None: ...

    def save_expressions(self, document_id: str, expressions: list[ParsedExpression]) -> None: ...

    def save_status_results(
        self, document_id: str, results: list[StatusEvaluationResult]
    ) -> None: ...

    def save_review_submission(
        self,
        document_id: str,
        graph: ReviewGraphAggregate,
        expressions: list[ParsedExpression],
        evidence: list[BackendEvidence],
        dimensional_evidence: list[DimensionalEvidence],
        status_results: list[StatusEvaluationResult],
        decisions: list[HumanDecision] | None = None,
        run_metadata: ReviewRunMetadata | None = None,
    ) -> None: ...

    def append_decision(self, decision: HumanDecision) -> None: ...

    def save_review_graph(self, graph: ReviewGraphAggregate) -> None: ...

    def append_candidates(self, document_id: str, candidates: list[Candidate]) -> None: ...

    def get_snapshot(self, document_id: str) -> ReviewSnapshot: ...

    def save_source_index(self, source_index: SourceIndex) -> None: ...

    def get_source_index(self, document_id: str) -> SourceIndex: ...

    def save_formalization_candidate_set(
        self, candidate_set: FormalizationCandidateSet, report: CandidateValidationReport
    ) -> None: ...

    def get_current_formalization_candidate_set(
        self, document_id: str
    ) -> tuple[FormalizationCandidateSet, CandidateValidationReport]: ...

    def save_review_cards(self, document_id: str, cards: list[ReviewCard]) -> None: ...

    def get_review_cards(self, document_id: str) -> list[ReviewCard]: ...

    def save_semantic_decision(self, decision: HumanSemanticDecision) -> None: ...

    def get_semantic_decisions(self, document_id: str) -> list[HumanSemanticDecision]: ...

    def save_confirmed_formalization(self, value: ConfirmedFormalization) -> None: ...

    def get_current_confirmed_formalization(self, document_id: str) -> ConfirmedFormalization: ...

    def save_proof_tasks(self, document_id: str, tasks: list[ProofTask]) -> None: ...

    def get_proof_tasks(
        self, document_id: str, formalization_version_id: str
    ) -> list[ProofTask]: ...

    def append_proof_evidence(self, evidence: ProofEvidence) -> None: ...

    def get_proof_evidence(self, document_id: str) -> list[ProofEvidence]: ...

    def save_annotated_artifact(self, artifact: AnnotatedArtifact) -> None: ...

    def get_annotated_artifact(self, document_id: str) -> AnnotatedArtifact | None: ...
