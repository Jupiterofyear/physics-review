from physics_review.application.ports.reporting import ReportRenderer
from physics_review.application.ports.repository import ReviewRepository
from physics_review.contracts.reporting import (
    FormalizationReportContext,
    ReportArtifact,
    ReportOptions,
)


class GenerateReport:
    def __init__(self, repository: ReviewRepository, renderer: ReportRenderer) -> None:
        self._repository = repository
        self._renderer = renderer

    def execute(self, document_id: str, options: ReportOptions) -> ReportArtifact:
        snapshot = self._repository.get_snapshot(document_id)
        return self._renderer.render(
            snapshot,
            options,
            formalization=self._formalization_context(document_id),
        )

    def _formalization_context(self, document_id: str) -> FormalizationReportContext | None:
        try:
            candidate_set, validation_report = (
                self._repository.get_current_formalization_candidate_set(document_id)
            )
        except KeyError:
            return None

        try:
            confirmed = self._repository.get_current_confirmed_formalization(document_id)
        except KeyError:
            confirmed = None
        proof_tasks = (
            self._repository.get_proof_tasks(document_id, confirmed.formalization_version_id)
            if confirmed is not None
            else []
        )
        return FormalizationReportContext(
            candidate_set=candidate_set,
            validation_report=validation_report,
            review_cards=self._repository.get_review_cards(document_id),
            semantic_decisions=self._repository.get_semantic_decisions(document_id),
            confirmed_formalization=confirmed,
            proof_tasks=proof_tasks,
            proof_evidence=self._repository.get_proof_evidence(document_id),
        )
