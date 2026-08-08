from typing import Literal

from physics_review.application.ports.formalization_provider import FormalizationProvider
from physics_review.application.ports.repository import ReviewRepository
from physics_review.contracts.formalization import (
    CandidateValidationReport,
    FormalizationCandidateSet,
    FormalizationRequest,
)
from physics_review.domain.candidate_validation import FormalizationCandidateValidator


class CreateFormalizationCandidates:
    def __init__(
        self,
        repository: ReviewRepository,
        provider: FormalizationProvider,
        validator: FormalizationCandidateValidator | None = None,
    ) -> None:
        self._repository = repository
        self._provider = provider
        self._validator = validator or FormalizationCandidateValidator()

    def execute(
        self,
        document_id: str,
        *,
        prompt_version: str = "formalization-v2",
        ir_version: Literal["logic-ir-v1", "math-ir-v2"] = "math-ir-v2",
        max_retries: int = 2,
    ) -> tuple[FormalizationCandidateSet, CandidateValidationReport]:
        source_index = self._repository.get_source_index(document_id)
        if not getattr(self._provider, "enabled", True):
            raise RuntimeError("AI_DISABLED: configure DEEPSEEK_API_KEY and AI_ENABLED=1")
        request = FormalizationRequest(
            document_id=document_id,
            source_index_version=source_index.source_index_version,
            source_name=source_index.source_snapshot.source_name,
            normalized_text=source_index.source_snapshot.normalized_text,
            source_objects=[item.model_dump(mode="json") for item in source_index.source_objects],
            formula_registry=[
                {
                    "formula_id": item.id,
                    "span": item.span.model_dump(mode="json"),
                    "latex_raw": item.latex_raw,
                    "latex_sha256": item.latex_sha256,
                }
                for item in source_index.formulas
            ],
            prompt_version=prompt_version,
            ir_version=ir_version,
        )
        if max_retries < 0 or max_retries > 3:
            raise ValueError("AI_RETRY_LIMIT_INVALID")
        last_report = None
        for _ in range(max_retries + 1):
            candidate_set = self._provider.propose(request)
            if candidate_set.document_id != document_id:
                raise ValueError("AI_DOCUMENT_MISMATCH")
            if candidate_set.ir_version != request.ir_version:
                raise ValueError("AI_IR_VERSION_MISMATCH path=$.ir_version")
            report = self._validator.validate(candidate_set, source_index)
            self._repository.save_formalization_candidate_set(candidate_set, report)
            if report.valid:
                return candidate_set, report
            last_report = report
            request = request.model_copy(
                update={
                    "diagnostic_feedback": [
                        {"code": item.code, "message": item.message, "path": item.path}
                        for item in report.errors
                    ]
                }
            )
        assert last_report is not None
        raise ValueError(
            "AI_CANDIDATE_MECHANICALLY_INVALID: "
            + "; ".join(item.code for item in last_report.errors)
        )
