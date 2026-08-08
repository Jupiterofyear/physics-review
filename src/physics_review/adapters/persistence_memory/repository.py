from copy import deepcopy

from physics_review.contracts.annotation import AnnotatedArtifact
from physics_review.contracts.document import DocumentSnapshot, ImportedDocumentAggregate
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


class InMemoryReviewRepository:
    def __init__(self) -> None:
        self._documents: dict[str, ImportedDocumentAggregate] = {}
        self._evidence: dict[str, list[BackendEvidence]] = {}
        self._decisions: dict[str, list[HumanDecision]] = {}
        self._graphs: dict[str, ReviewGraphAggregate] = {}
        self._candidates: dict[str, list[Candidate]] = {}
        self._dimensional_evidence: dict[str, list[DimensionalEvidence]] = {}
        self._expressions: dict[str, list[ParsedExpression]] = {}
        self._status_results: dict[str, list[StatusEvaluationResult]] = {}
        self._source_indexes: dict[str, SourceIndex] = {}
        self._candidate_sets: dict[
            str, list[tuple[FormalizationCandidateSet, CandidateValidationReport]]
        ] = {}
        self._review_cards: dict[str, list[ReviewCard]] = {}
        self._semantic_decisions: dict[str, list[HumanSemanticDecision]] = {}
        self._confirmed_formalizations: dict[str, list[ConfirmedFormalization]] = {}
        self._proof_tasks: dict[tuple[str, str], list[ProofTask]] = {}
        self._proof_evidence: dict[str, list[ProofEvidence]] = {}
        self._annotated_artifacts: dict[str, AnnotatedArtifact] = {}

    def save_import(self, aggregate) -> None:
        document = aggregate.document
        if not isinstance(document, DocumentSnapshot):
            raise TypeError("aggregate.document must be a DocumentSnapshot")
        if document.id in self._documents:
            raise ValueError(f"document already exists: {document.id}")
        self._documents[document.id] = deepcopy(aggregate)

    def append_evidence(self, evidence: BackendEvidence) -> None:
        existing_items = self._evidence.setdefault(evidence.obligation_id, [])
        for existing in existing_items:
            if existing.id != evidence.id:
                continue
            if (
                existing.model_copy(
                    update={"created_at": evidence.created_at, "duration_ms": evidence.duration_ms}
                )
                != evidence
            ):
                raise ValueError(f"evidence id collision: {evidence.id}")
            return
        existing_items.append(deepcopy(evidence))

    def append_decision(self, decision: HumanDecision) -> None:
        self._decisions.setdefault(decision.question_id, []).append(deepcopy(decision))

    def append_dimensional_evidence(self, evidence: DimensionalEvidence) -> None:
        document_id = evidence.document_id or ""
        self._dimensional_evidence.setdefault(document_id, []).append(deepcopy(evidence))

    def save_expressions(self, document_id: str, expressions: list[ParsedExpression]) -> None:
        if document_id not in self._documents:
            raise KeyError(f"unknown document: {document_id}")
        self._expressions[document_id] = deepcopy(expressions)

    def save_status_results(self, document_id: str, results: list[StatusEvaluationResult]) -> None:
        if document_id not in self._documents:
            raise KeyError(f"unknown document: {document_id}")
        self._status_results[document_id] = deepcopy(results)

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
    ) -> None:
        if document_id not in self._documents:
            raise KeyError(f"unknown document: {document_id}")
        if graph.document_id != document_id:
            raise ValueError("STORE_DOCUMENT_MISMATCH: review submission document IDs differ")
        previous = (
            deepcopy(self._graphs),
            deepcopy(self._expressions),
            deepcopy(self._status_results),
            deepcopy(self._evidence),
            deepcopy(self._dimensional_evidence),
            deepcopy(self._decisions),
        )
        try:
            self._graphs[document_id] = deepcopy(graph)
            if run_metadata is not None:
                self._graphs[document_id] = self._graphs[document_id].model_copy(
                    update={"run_metadata": run_metadata}
                )
            self._expressions[document_id] = deepcopy(expressions)
            self._status_results[document_id] = deepcopy(status_results)
            for item in evidence:
                if item.document_id not in {None, document_id}:
                    raise ValueError("STORE_EVIDENCE_DOCUMENT_MISMATCH")
                self.append_evidence(item.model_copy(update={"document_id": document_id}))
            for dimensional_item in dimensional_evidence:
                if dimensional_item.document_id not in {None, document_id}:
                    raise ValueError("STORE_DIMENSIONAL_DOCUMENT_MISMATCH")
                owned_dimensional = dimensional_item.model_copy(update={"document_id": document_id})
                existing = self._dimensional_evidence.setdefault(document_id, [])
                if not any(value.id == owned_dimensional.id for value in existing):
                    existing.append(deepcopy(owned_dimensional))
            for decision_item in decisions or []:
                if decision_item.document_id not in {None, document_id}:
                    raise ValueError("STORE_DECISION_DOCUMENT_MISMATCH")
                owned_decision = decision_item.model_copy(update={"document_id": document_id})
                self._decisions.setdefault(owned_decision.question_id, []).append(
                    deepcopy(owned_decision)
                )
        except Exception:
            (
                self._graphs,
                self._expressions,
                self._status_results,
                self._evidence,
                self._dimensional_evidence,
                self._decisions,
            ) = previous
            raise

    def save_review_graph(self, graph) -> None:
        if graph.document_id not in self._documents:
            raise KeyError(f"unknown document: {graph.document_id}")
        self._graphs[graph.document_id] = deepcopy(graph)

    def append_candidates(self, document_id: str, candidates: list[Candidate]) -> None:
        if document_id not in self._documents:
            raise KeyError(f"unknown document: {document_id}")
        self._candidates.setdefault(document_id, []).extend(deepcopy(candidates))

    def get_snapshot(self, document_id: str) -> ReviewSnapshot:
        if document_id not in self._documents:
            raise KeyError(f"unknown document: {document_id}")
        aggregate = deepcopy(self._documents[document_id])
        graph = deepcopy(self._graphs.get(document_id))
        known_refs = (
            {item.id for item in getattr(aggregate, "formulas", [])}
            | {item.id for item in getattr(graph, "conditions", [])}
            | {item.id for item in getattr(graph, "derivations", [])}
            | set(getattr(graph, "conclusion_ids", []))
        )
        evidence = [
            item
            for items in self._evidence.values()
            for item in items
            if item.document_id == document_id
            or (
                item.document_id is None
                and len(self._documents) == 1
                and known_refs.intersection(item.source_refs)
            )
        ]
        question_ids = {item.id for item in getattr(graph, "questions", [])}
        decisions = [
            item
            for items in self._decisions.values()
            for item in items
            if (
                item.document_id == document_id
                or (
                    item.document_id is None
                    and len(self._documents) == 1
                    and (not graph or not question_ids or item.question_id in question_ids)
                )
            )
        ]
        return ReviewSnapshot(
            document=aggregate.document,
            blocks=list(getattr(aggregate, "blocks", [])),
            formulas=list(getattr(aggregate, "formulas", [])),
            expressions=deepcopy(self._expressions.get(document_id, [])),
            symbol_declarations=(
                list(getattr(graph, "symbol_declarations", []))
                if graph
                else [
                    item
                    for expression in self._expressions.get(document_id, [])
                    for item in expression.declarations
                ]
            ),
            scope_parents=dict(getattr(graph, "scope_parents", {}))
            if graph
            else {"document": None},
            conditions=list(getattr(graph, "conditions", [])) if graph else [],
            derivations=list(getattr(graph, "derivations", [])) if graph else [],
            conclusion_ids=list(getattr(graph, "conclusion_ids", [])) if graph else [],
            edges=list(getattr(graph, "edges", [])) if graph else [],
            evidence=evidence,
            dimensional_evidence=deepcopy(self._dimensional_evidence.get(document_id, [])),
            questions=list(getattr(graph, "questions", [])) if graph else [],
            unresolved_issue_ids=list(getattr(graph, "unresolved_issue_ids", [])) if graph else [],
            decisions=decisions,
            candidates=deepcopy(self._candidates.get(document_id, [])),
            status_results=deepcopy(self._status_results.get(document_id, [])),
            run_metadata=getattr(graph, "run_metadata", None) if graph else None,
        )

    def save_source_index(self, source_index: SourceIndex) -> None:
        if source_index.document_id not in self._documents:
            raise KeyError(f"unknown document: {source_index.document_id}")
        existing = self._source_indexes.get(source_index.document_id)
        if existing is not None and existing.model_dump(mode="json") != source_index.model_dump(
            mode="json"
        ):
            raise ValueError(f"source index collision: {source_index.document_id}")
        self._source_indexes[source_index.document_id] = deepcopy(source_index)

    def get_source_index(self, document_id: str) -> SourceIndex:
        if document_id not in self._source_indexes:
            raise KeyError(f"source index not found: {document_id}")
        return deepcopy(self._source_indexes[document_id])

    def save_formalization_candidate_set(
        self, candidate_set: FormalizationCandidateSet, report: CandidateValidationReport
    ) -> None:
        if candidate_set.document_id not in self._documents:
            raise KeyError(f"unknown document: {candidate_set.document_id}")
        if report.candidate_set_id != candidate_set.candidate_set_id:
            raise ValueError("FORMALIZATION_REPORT_CANDIDATE_MISMATCH")
        values = self._candidate_sets.setdefault(candidate_set.document_id, [])
        for existing, existing_report in values:
            if existing.candidate_set_id != candidate_set.candidate_set_id:
                continue
            if existing.model_dump(mode="json") != candidate_set.model_dump(
                mode="json"
            ) or existing_report.model_dump(mode="json") != report.model_dump(mode="json"):
                raise ValueError(f"candidate set collision: {candidate_set.candidate_set_id}")
            return
        values.append((deepcopy(candidate_set), deepcopy(report)))

    def get_current_formalization_candidate_set(
        self, document_id: str
    ) -> tuple[FormalizationCandidateSet, CandidateValidationReport]:
        values = self._candidate_sets.get(document_id, [])
        if not values:
            raise KeyError(f"formalization candidates not found: {document_id}")
        candidate, report = values[-1]
        return deepcopy(candidate), deepcopy(report)

    def save_review_cards(self, document_id: str, cards: list[ReviewCard]) -> None:
        if document_id not in self._documents:
            raise KeyError(f"unknown document: {document_id}")
        if any(card.document_id != document_id for card in cards):
            raise ValueError("REVIEW_CARD_DOCUMENT_MISMATCH")
        self._review_cards[document_id] = deepcopy(cards)

    def get_review_cards(self, document_id: str) -> list[ReviewCard]:
        cards = self._review_cards.get(document_id, [])
        candidate_sets = self._candidate_sets.get(document_id, [])
        if candidate_sets:
            current_candidate_set_id = candidate_sets[-1][0].candidate_set_id
            cards = [card for card in cards if card.candidate_set_id == current_candidate_set_id]
        return deepcopy(cards)

    def save_semantic_decision(self, decision: HumanSemanticDecision) -> None:
        if decision.document_id not in self._documents:
            raise KeyError(f"unknown document: {decision.document_id}")
        values = self._semantic_decisions.setdefault(decision.document_id, [])
        for existing in values:
            if existing.decision_id == decision.decision_id:
                if existing.model_dump(mode="json") != decision.model_dump(mode="json"):
                    raise ValueError(f"decision id collision: {decision.decision_id}")
                return
        values.append(deepcopy(decision))

    def get_semantic_decisions(self, document_id: str) -> list[HumanSemanticDecision]:
        return deepcopy(self._semantic_decisions.get(document_id, []))

    def save_confirmed_formalization(self, value: ConfirmedFormalization) -> None:
        if value.document_id not in self._documents:
            raise KeyError(f"unknown document: {value.document_id}")
        values = self._confirmed_formalizations.setdefault(value.document_id, [])
        for existing in values:
            if existing.formalization_version_id == value.formalization_version_id:
                if existing.model_dump(mode="json") != value.model_dump(mode="json"):
                    raise ValueError(
                        f"formalization version collision: {value.formalization_version_id}"
                    )
                return
        values.append(deepcopy(value))

    def get_current_confirmed_formalization(self, document_id: str) -> ConfirmedFormalization:
        values = self._confirmed_formalizations.get(document_id, [])
        if not values:
            raise KeyError(f"confirmed formalization not found: {document_id}")
        return deepcopy(values[-1])

    def save_proof_tasks(self, document_id: str, tasks: list[ProofTask]) -> None:
        if document_id not in self._documents:
            raise KeyError(f"unknown document: {document_id}")
        if not tasks:
            return
        version = tasks[0].formalization_version_id
        values = self._proof_tasks.setdefault((document_id, version), [])
        existing_by_id = {item.proof_task_id: item for item in values}
        for task in tasks:
            if task.document_id != document_id or task.formalization_version_id != version:
                raise ValueError("PROOF_TASK_DOCUMENT_MISMATCH")
            existing = existing_by_id.get(task.proof_task_id)
            if existing is not None and existing.model_dump(mode="json") != task.model_dump(
                mode="json"
            ):
                raise ValueError(f"proof task collision: {task.proof_task_id}")
            if existing is None:
                values.append(deepcopy(task))

    def get_proof_tasks(self, document_id: str, formalization_version_id: str) -> list[ProofTask]:
        return deepcopy(self._proof_tasks.get((document_id, formalization_version_id), []))

    def append_proof_evidence(self, evidence: ProofEvidence) -> None:
        if evidence.document_id not in self._documents:
            raise KeyError(f"unknown document: {evidence.document_id}")
        values = self._proof_evidence.setdefault(evidence.document_id, [])
        for existing in values:
            if existing.proof_evidence_id == evidence.proof_evidence_id:
                if existing.model_dump(mode="json") != evidence.model_dump(mode="json"):
                    raise ValueError(f"proof evidence collision: {evidence.proof_evidence_id}")
                return
        values.append(deepcopy(evidence))

    def get_proof_evidence(self, document_id: str) -> list[ProofEvidence]:
        return deepcopy(self._proof_evidence.get(document_id, []))

    def save_annotated_artifact(self, artifact: AnnotatedArtifact) -> None:
        if artifact.document_id not in self._documents:
            raise KeyError(f"unknown document: {artifact.document_id}")
        existing = self._annotated_artifacts.get(artifact.document_id)
        if existing is not None and existing.artifact_id == artifact.artifact_id:
            if self._artifact_identity(existing) != self._artifact_identity(artifact):
                raise ValueError(f"artifact collision: {artifact.artifact_id}")
        self._annotated_artifacts[artifact.document_id] = deepcopy(artifact)

    @staticmethod
    def _artifact_identity(artifact: AnnotatedArtifact) -> dict:
        payload = artifact.model_dump(mode="json")
        payload.pop("generated_at", None)
        payload.pop("output_directory", None)
        return payload

    def get_annotated_artifact(self, document_id: str) -> AnnotatedArtifact | None:
        return deepcopy(self._annotated_artifacts.get(document_id))
