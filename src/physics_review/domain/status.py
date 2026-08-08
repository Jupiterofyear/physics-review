from collections.abc import Mapping

from physics_review.contracts.common import ReviewState, ReviewStatus
from physics_review.contracts.reasoning import (
    StatusEvaluationRequest,
    StatusEvaluationResult,
    StatusReason,
)
from physics_review.contracts.review import BackendEvidence, BackendResult


class ConservativeStatusEngine:
    def evaluate(self, request: StatusEvaluationRequest) -> StatusEvaluationResult:
        mathematical, mathematical_reasons = self._mathematical_status(request)
        physical, physical_reasons = self._physical_status(request)
        state = ReviewState(
            fidelity=self._fidelity_status(request.current_state),
            mathematical=mathematical,
            physical=physical,
        )
        return StatusEvaluationResult(
            object_id=request.object_id,
            state=state,
            reasons=[*mathematical_reasons, *physical_reasons],
        )

    @staticmethod
    def _fidelity_status(current_state: ReviewState) -> ReviewStatus:
        return current_state.fidelity

    def _physical_status(
        self,
        request: StatusEvaluationRequest,
    ) -> tuple[ReviewStatus, list[StatusReason]]:
        current = request.current_state.physical
        if current in {
            ReviewStatus.refuted,
            ReviewStatus.ambiguous,
            ReviewStatus.inapplicable,
            ReviewStatus.superseded,
            ReviewStatus.unsupported,
        }:
            return current, [
                self._reason(
                    f"STATUS_PHYSICAL_{current.value.upper().replace('-', '_')}",
                    f"physical status is {current.value}",
                    [],
                )
            ]
        blockers = [
            object_id
            for object_id, state in request.prerequisite_states.items()
            if state.physical != ReviewStatus.verified
        ]
        if blockers:
            status = self._status_for_dimension_blockers(
                request.prerequisite_states,
                dimension="physical",
            )
            return status, [
                self._reason(
                    "STATUS_PHYSICAL_PREREQUISITE_BLOCKED",
                    "a required physical or model prerequisite is not verified",
                    blockers,
                )
            ]
        return current, []

    def _mathematical_status(
        self, request: StatusEvaluationRequest
    ) -> tuple[ReviewStatus, list[StatusReason]]:
        evidence = [item for item in request.evidence if isinstance(item, BackendEvidence)]
        prerequisite_states = request.prerequisite_states

        if any(item.status.value == "inconsistent" for item in request.dimensional_evidence):
            return ReviewStatus.refuted, [
                self._reason(
                    "STATUS_DIMENSIONAL_INCONSISTENT",
                    "a dimensional analysis backend found incompatible dimensions",
                    [
                        item.expression_ref
                        for item in request.dimensional_evidence
                        if item.status.value == "inconsistent"
                    ],
                )
            ]

        if request.current_state.mathematical == ReviewStatus.superseded:
            return ReviewStatus.superseded, [
                self._reason("STATUS_SUPERSEDED", "object was superseded", [])
            ]
        if request.current_state.mathematical == ReviewStatus.inapplicable:
            return ReviewStatus.inapplicable, [
                self._reason("STATUS_INAPPLICABLE", "object is marked inapplicable", [])
            ]
        if request.current_state.mathematical == ReviewStatus.unsupported:
            return ReviewStatus.unsupported, [
                self._reason("STATUS_UNSUPPORTED", "object uses unsupported mathematics", [])
            ]

        results = {item.result for item in evidence}
        if BackendResult.proved in results and BackendResult.disproved in results:
            return ReviewStatus.backend_conflict, [
                self._reason(
                    "STATUS_BACKEND_CONFLICT",
                    "backends produced inconsistent results",
                    [item.obligation_id for item in evidence],
                )
            ]
        if BackendResult.disproved in results:
            return ReviewStatus.refuted, [
                self._reason(
                    "STATUS_DISPROVED",
                    "a mathematical backend produced a counterexample or failed identity",
                    [
                        item.obligation_id
                        for item in evidence
                        if item.result == BackendResult.disproved
                    ],
                )
            ]

        parse_blockers = [
            item.obligation_id
            for item in evidence
            if any(
                diagnostic.severity == "error" and diagnostic.code.startswith("PARSE_")
                for diagnostic in item.diagnostics
            )
        ]
        if parse_blockers:
            return ReviewStatus.unverified, [
                self._reason(
                    "STATUS_PARSE_INCOMPLETE",
                    "the registered expression has unresolved parsing diagnostics",
                    parse_blockers,
                )
            ]

        prerequisite_blockers = self._prerequisite_blockers(prerequisite_states)
        if prerequisite_blockers:
            blocking_status = self._status_for_blockers(prerequisite_states)
            return blocking_status, [
                self._reason(
                    "STATUS_PREREQUISITE_BLOCKED",
                    "a required prerequisite is not verified",
                    prerequisite_blockers,
                )
            ]

        if BackendResult.proved not in results and any(
            item.result in {BackendResult.error, BackendResult.timeout} for item in evidence
        ):
            return ReviewStatus.unverified, [
                self._reason(
                    "STATUS_EVIDENCE_INCOMPLETE",
                    "backend evidence is incomplete or timed out",
                    [item.obligation_id for item in evidence],
                )
            ]
        if any(
            item.status.value in {"unknown", "incomplete"} for item in request.dimensional_evidence
        ):
            return ReviewStatus.unverified, [
                self._reason(
                    "STATUS_DIMENSIONAL_INCOMPLETE",
                    "dimensional evidence is unavailable or incomplete",
                    [item.expression_ref for item in request.dimensional_evidence],
                )
            ]
        if BackendResult.proved not in results and BackendResult.unknown in results:
            return ReviewStatus.unverified, [
                self._reason(
                    "STATUS_UNKNOWN",
                    "backend could not establish the obligation",
                    [item.obligation_id for item in evidence],
                )
            ]
        if (
            any(item.generated_condition_expressions for item in evidence)
            and not request.active_condition_ids
        ):
            return ReviewStatus.unverified, [
                self._reason(
                    "STATUS_CONDITIONS_UNCONFIRMED",
                    "generated domain conditions have not been activated",
                    [item.obligation_id for item in evidence],
                )
            ]
        if BackendResult.proved in results:
            return ReviewStatus.verified, [
                self._reason("STATUS_VERIFIED", "all supplied mathematical evidence is proved", [])
            ]
        return ReviewStatus.unverified, [
            self._reason(
                "STATUS_NO_PROOF", "no complete mathematical proof evidence is available", []
            )
        ]

    @staticmethod
    def _prerequisite_blockers(states: Mapping[str, ReviewState]) -> list[str]:
        return [
            object_id
            for object_id, state in states.items()
            if state.mathematical != ReviewStatus.verified
        ]

    @staticmethod
    def _status_for_blockers(states: Mapping[str, ReviewState]) -> ReviewStatus:
        return ConservativeStatusEngine._status_for_dimension_blockers(
            states, dimension="mathematical"
        )

    @staticmethod
    def _status_for_dimension_blockers(
        states: Mapping[str, ReviewState],
        *,
        dimension: str,
    ) -> ReviewStatus:
        statuses = {getattr(state, dimension) for state in states.values()}
        if ReviewStatus.refuted in statuses:
            return ReviewStatus.refuted
        if ReviewStatus.ambiguous in statuses:
            return ReviewStatus.ambiguous
        if ReviewStatus.inapplicable in statuses:
            return ReviewStatus.inapplicable
        if ReviewStatus.superseded in statuses:
            return ReviewStatus.superseded
        if ReviewStatus.unsupported in statuses:
            return ReviewStatus.unsupported
        return ReviewStatus.unverified

    @staticmethod
    def _reason(code: str, message: str, blocking_refs: list[str]) -> StatusReason:
        return StatusReason(code=code, message=message, blocking_refs=blocking_refs)
