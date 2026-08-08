from collections.abc import Sequence

from physics_review.contracts.review import Candidate, CandidateRequest


class CandidateValidationRules:
    def validate(
        self,
        request: CandidateRequest,
        candidates: Sequence[Candidate],
    ) -> list[Candidate]:
        known_ids = (
            {item.id for item in request.formula_records}
            | {item.id for item in request.known_conditions}
            | set(request.known_object_ids)
        )
        valid: list[Candidate] = []
        for candidate in candidates:
            self._validate_candidate(request, candidate, known_ids)
            valid.append(candidate)
        return valid

    @staticmethod
    def _validate_candidate(
        request: CandidateRequest,
        candidate: Candidate,
        known_ids: set[str],
    ) -> None:
        excerpts = request.excerpts
        if not excerpts:
            raise ValueError(f"AI_NO_SOURCE_EXCERPT: {candidate.id}")
        for span in candidate.source_spans:
            if span.document_id != request.document_id:
                raise ValueError(f"AI_SOURCE_DOCUMENT_MISMATCH: {candidate.id}")
            if not any(
                excerpt.span.start_offset <= span.start_offset
                and span.end_offset <= excerpt.span.end_offset
                for excerpt in excerpts
            ):
                raise ValueError(f"AI_SOURCE_OUTSIDE_EXCERPT: {candidate.id}")
        unknown_refs = set(candidate.referenced_object_ids) - known_ids
        if unknown_refs:
            raise ValueError(
                f"AI_UNKNOWN_REFERENCE: {candidate.id}: {', '.join(sorted(unknown_refs))}"
            )
        if not candidate.affected_object_ids:
            raise ValueError(f"AI_NO_AFFECTED_OBJECT: {candidate.id}")
        if known_ids and set(candidate.affected_object_ids) - known_ids:
            raise ValueError(f"AI_UNKNOWN_AFFECTED_OBJECT: {candidate.id}")
        if any(
            marker in candidate.statement.lower()
            for marker in ("verified", "proved", "已验证", "证明成立")
        ):
            raise ValueError(f"AI_CLAIMS_VERIFICATION: {candidate.id}")
