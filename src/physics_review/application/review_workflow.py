import hashlib
from collections.abc import Sequence

from physics_review.application.build_review import BuildReview
from physics_review.application.ports.math_backend import MathBackend
from physics_review.application.ports.repository import ReviewRepository
from physics_review.application.ports.status import StatusEngine
from physics_review.application.recalculate_statuses import RecalculateStatuses
from physics_review.application.verify_obligation import (
    VerifyDimensionalObligation,
    VerifyObligation,
)
from physics_review.contracts.common import ReviewState, ReviewStatus
from physics_review.contracts.conditions import Condition, ConditionKind, ScopeKind
from physics_review.contracts.math import ParsedExpression, SymbolDeclaration
from physics_review.contracts.reasoning import StatusEvaluationResult
from physics_review.contracts.review import (
    BackendEvidence,
    DependencyEdge,
    ReviewGraphAggregate,
    ReviewRunMetadata,
    ReviewSnapshot,
)
from physics_review.contracts.verification import (
    DimensionalEvidence,
    MathObligation,
    ObligationKind,
)
from physics_review.domain.graph import DependencyGraphRules
from physics_review.domain.status import ConservativeStatusEngine


class VerifyReview:
    def __init__(
        self,
        repository: ReviewRepository,
        math_backends: Sequence[MathBackend],
        dimensional_backend,
        graph=None,
        status_engine: StatusEngine | None = None,
        parser=None,
        run_metadata: ReviewRunMetadata | None = None,
    ) -> None:
        self._repository = repository
        self._math_backends = list(math_backends)
        self._dimensional_backend = dimensional_backend
        self._graph = graph
        self._status_engine = status_engine or ConservativeStatusEngine()
        self._parser = parser
        self._run_metadata = run_metadata

    def execute(self, document_id: str) -> dict:
        snapshot = self._repository.get_snapshot(document_id)
        graph = self._graph_from_snapshot(snapshot)
        expressions = self._parse_expressions(snapshot, graph, self._parser)
        graph = graph.model_copy(update={"expressions": expressions})
        if self._run_metadata is not None:
            graph = graph.model_copy(update={"run_metadata": self._run_metadata})
        builder = BuildReview(
            self._graph or DependencyGraphRules(scope_parents={"document": None}), self._repository
        )
        builder.validate(graph)

        evidence_by_object: dict[str, list[BackendEvidence]] = {}
        dimensional: list[DimensionalEvidence] = []
        generated_conditions = list(graph.conditions)
        expression_map = {item.formula_id: item for item in expressions}
        condition_map = {item.id: item for item in generated_conditions}
        for derivation in graph.derivations:
            conclusion = expression_map.get(derivation.conclusion_ref)
            if conclusion is None or conclusion.expression_text is None:
                continue
            premise_candidates = [
                expression_map[item].expression_text
                for item in derivation.premise_refs
                if item in expression_map and expression_map[item].expression_text is not None
            ]
            premises = [item for item in premise_candidates if isinstance(item, str)]
            assumption_candidates = [
                condition_map[item].formal_expression
                for item in derivation.condition_refs
                if item in condition_map and condition_map[item].formal_expression
            ]
            assumptions = [item for item in assumption_candidates if isinstance(item, str)]
            declarations = self._declarations(conclusion, graph.symbol_declarations)
            obligation = MathObligation(
                id=f"OB-{derivation.id}",
                document_id=document_id,
                kind=ObligationKind.equality,
                premise_expressions=premises,
                conclusion_expression=conclusion.expression_text,
                assumption_expressions=assumptions,
                symbol_declarations=declarations,
                source_refs=[
                    derivation.id,
                    *derivation.premise_refs,
                    *derivation.condition_refs,
                    derivation.conclusion_ref,
                ],
                timeout_seconds=10,
            )
            evidence = VerifyObligation(self._math_backends, self._repository).execute(
                obligation,
                persist=False,
            )
            parse_diagnostics = [
                diagnostic
                for reference in [*derivation.premise_refs, derivation.conclusion_ref]
                if reference in expression_map
                for diagnostic in expression_map[reference].diagnostics
                if diagnostic.severity == "error"
            ]
            if parse_diagnostics:
                evidence = [
                    item.model_copy(update={"diagnostics": [*item.diagnostics, *parse_diagnostics]})
                    for item in evidence
                ]
            evidence_by_object[derivation.id] = evidence
            for item in evidence:
                for expression in item.generated_condition_expressions:
                    condition = self._condition_for_generated(
                        document_id,
                        derivation.id,
                        expression,
                        item.source_refs,
                    ).model_copy(update={"evidence_ids": [item.id]})
                    if condition.id not in condition_map:
                        condition_map[condition.id] = condition
                        generated_conditions.append(condition)
            if any(item.unit for item in declarations):
                dimensional_obligation = obligation.model_copy(
                    update={"dimensional_expression": conclusion.expression_text}
                )
                dimensional.append(
                    VerifyDimensionalObligation(
                        self._dimensional_backend, self._repository
                    ).execute(dimensional_obligation, persist=False)
                )

        generated_edges = list(graph.edges)
        existing_edge_pairs = {(edge.from_ref, edge.to_ref) for edge in generated_edges}
        for condition in generated_conditions:
            if not condition.id.startswith("COND-AUTO-"):
                continue
            if condition.scope_ref not in {item.id for item in graph.derivations}:
                continue
            pair = (condition.id, condition.scope_ref)
            if pair in existing_edge_pairs:
                continue
            digest = hashlib.sha256(f"{condition.id}:{condition.scope_ref}".encode()).hexdigest()[
                :16
            ]
            generated_edges.append(
                DependencyEdge(
                    id=f"EDGE-AUTO-{digest}",
                    from_ref=condition.id,
                    to_ref=condition.scope_ref,
                    relation="condition",
                    scope_ref="document",
                    source="mechanical",
                )
            )
            existing_edge_pairs.add(pair)
        graph = graph.model_copy(
            update={"conditions": generated_conditions, "edges": generated_edges}
        )
        builder.validate(graph)
        new_evidence = [item for items in evidence_by_object.values() for item in items]
        working_snapshot = snapshot.model_copy(
            update={
                "expressions": expressions,
                "conditions": generated_conditions,
                "edges": generated_edges,
                "evidence": [*snapshot.evidence, *new_evidence],
                "dimensional_evidence": [*snapshot.dimensional_evidence, *dimensional],
                "symbol_declarations": graph.symbol_declarations,
                "scope_parents": graph.scope_parents,
            }
        )
        results, updated_graph = RecalculateReview(
            self._repository,
            status_engine=self._status_engine,
        ).calculate(working_snapshot, changed_object_ids=())
        updated_graph = updated_graph.model_copy(
            update={
                "expressions": expressions,
                "conditions": generated_conditions,
                "edges": generated_edges,
            }
        )
        persisted_results = list(results.values())
        save_submission = getattr(self._repository, "save_review_submission", None)
        if save_submission is not None:
            save_submission(
                document_id,
                updated_graph,
                expressions,
                new_evidence,
                dimensional,
                persisted_results,
                decisions=snapshot.decisions,
                run_metadata=self._run_metadata,
            )
        else:
            self._repository.save_expressions(document_id, expressions)
            for item in new_evidence:
                self._repository.append_evidence(item)
            for dimensional_evidence_item in dimensional:
                self._repository.append_dimensional_evidence(dimensional_evidence_item)
            self._repository.save_status_results(document_id, persisted_results)
            self._repository.save_review_graph(updated_graph)
        return {
            "document_id": document_id,
            "expression_count": len(expressions),
            "evidence_count": sum(len(items) for items in evidence_by_object.values()),
            "dimensional_evidence_count": len(dimensional),
            "generated_condition_count": len(generated_conditions) - len(snapshot.conditions),
            "status_results": [item.model_dump(mode="json") for item in results.values()],
        }

    def _parse_expressions(
        self,
        snapshot: ReviewSnapshot,
        graph: ReviewGraphAggregate,
        parser=None,
    ) -> list[ParsedExpression]:
        if parser is None:
            raise RuntimeError("PARSE_NOT_CONFIGURED: a math parser is required for verification")
        existing = {item.formula_id: item for item in snapshot.expressions}
        declared_by_name = {item.name: item for item in graph.symbol_declarations}
        result: list[ParsedExpression] = []
        for formula in snapshot.formulas:
            previous = existing.get(formula.id)
            if previous is not None and not any(
                (name in declared_by_name and declared_by_name[name] != declaration)
                or (
                    name not in declared_by_name
                    and any(
                        getattr(declaration, field) is not None
                        for field in ("mathematical_type", "domain", "unit")
                    )
                )
                for declaration in previous.declarations
                for name in [declaration.name]
            ):
                result.append(previous)
                continue
            result.append(parser.parse(formula, graph.symbol_declarations))
        return result

    @staticmethod
    def _declarations(
        parsed: ParsedExpression,
        declared: Sequence[SymbolDeclaration],
    ) -> list[SymbolDeclaration]:
        by_name = {item.name: item for item in declared}
        by_name.update({item.name: item for item in parsed.declarations})
        return [by_name[name] for name in parsed.free_symbols if name in by_name]

    @staticmethod
    def _condition_for_generated(
        document_id: str,
        derivation_id: str,
        expression: str,
        source_refs: Sequence[str],
    ) -> Condition:
        digest = hashlib.sha256(f"{derivation_id}\n{expression}".encode()).hexdigest()[:16]
        return Condition(
            id=f"COND-AUTO-{digest}",
            statement=expression,
            formal_expression=expression,
            formal_language="sympy-text-v1",
            kind=ConditionKind.mathematical,
            scope_kind=ScopeKind.step,
            scope_ref=derivation_id,
            supports=list(source_refs) or [derivation_id],
            status=ReviewStatus.unverified,
        )

    @staticmethod
    def _dimension_expression(expression: str) -> str:
        if not expression.startswith("Equality(") or not expression.endswith(")"):
            return expression
        body = expression[len("Equality(") : -1]
        depth = 0
        for index, character in enumerate(body):
            if character in "([{":
                depth += 1
            elif character in ")]}":
                depth -= 1
            elif character == "," and depth == 0:
                return f"{body[:index].strip()} = {body[index + 1 :].strip()}"
        return expression

    @staticmethod
    def _graph_from_snapshot(snapshot: ReviewSnapshot) -> ReviewGraphAggregate:
        return ReviewGraphAggregate(
            document_id=snapshot.document.id,
            conditions=snapshot.conditions,
            derivations=snapshot.derivations,
            conclusion_ids=snapshot.conclusion_ids,
            edges=snapshot.edges,
            questions=snapshot.questions,
            unresolved_issue_ids=snapshot.unresolved_issue_ids,
            expressions=snapshot.expressions,
            symbol_declarations=snapshot.symbol_declarations,
            scope_parents=snapshot.scope_parents or {"document": None},
            status_results=snapshot.status_results,
            run_metadata=snapshot.run_metadata,
        )

    def _graph_for(self, aggregate: ReviewGraphAggregate):
        return DependencyGraphRules(scope_parents=aggregate.scope_parents or {"document": None})


class RecalculateReview:
    def __init__(
        self,
        repository: ReviewRepository,
        *,
        status_engine: StatusEngine | None = None,
        dimensional_by_object=None,
    ) -> None:
        self._repository = repository
        self._status_engine = status_engine or ConservativeStatusEngine()
        self._dimensional_by_object = dimensional_by_object or {}

    def execute(
        self,
        document_id: str,
        *,
        changed_object_ids: Sequence[str] = (),
    ) -> list[StatusEvaluationResult]:
        snapshot = self._repository.get_snapshot(document_id)
        results, updated = self.calculate(snapshot, changed_object_ids=changed_object_ids)
        merged_results = {item.object_id: item for item in snapshot.status_results}
        merged_results.update(results)
        persisted_results = list(merged_results.values())
        self._repository.save_status_results(document_id, persisted_results)
        self._repository.save_review_graph(
            updated.model_copy(update={"status_results": persisted_results})
        )
        return list(results.values())

    def calculate(
        self,
        snapshot: ReviewSnapshot,
        *,
        changed_object_ids: Sequence[str] = (),
    ) -> tuple[dict[str, StatusEvaluationResult], ReviewGraphAggregate]:
        aggregate = VerifyReview._graph_from_snapshot(snapshot)
        graph = DependencyGraphRules(scope_parents=aggregate.scope_parents or {"document": None})
        BuildReview(graph, self._repository).validate(aggregate)
        nodes = self._nodes(snapshot)
        report = graph.validate(nodes, snapshot.edges)
        if not report.valid:
            raise ValueError(
                "GRAPH_INVALID: "
                + ", ".join(item.code for item in report.issues if item.severity == "error")
            )
        states = self._initial_states(snapshot, nodes)
        evidence_by_object: dict[str, list[BackendEvidence]] = {}
        for evidence in snapshot.evidence:
            for object_id in nodes:
                if (
                    object_id in evidence.source_refs
                    or object_id == evidence.obligation_id.removeprefix("OB-")
                ):
                    evidence_by_object.setdefault(object_id, []).append(evidence)
        active_conditions = self._active_conditions(snapshot)
        dimensional_by_object = self._dimensional_by_object or self._dimensional_map(
            snapshot.dimensional_evidence
        )
        results = RecalculateStatuses(
            graph,
            self._status_engine,
        ).execute(
            states=states,
            evidence_by_object=evidence_by_object,
            dimensional_evidence_by_object=dimensional_by_object,
            active_condition_ids_by_object=active_conditions,
            changed_object_ids=changed_object_ids,
            edges=snapshot.edges,
            preserve_object_ids=[item.id for item in snapshot.conditions],
        )
        updated_derivations = [
            item.model_copy(
                update={
                    "state": results.get(
                        item.id, StatusEvaluationResult(object_id=item.id, state=item.state)
                    ).state
                }
            )
            for item in snapshot.derivations
        ]
        updated = aggregate.model_copy(
            update={"derivations": updated_derivations, "status_results": list(results.values())}
        )
        return results, updated

    @staticmethod
    def _dimensional_map(evidence: Sequence) -> dict[str, list]:
        result: dict[str, list] = {}
        for item in evidence:
            if item.obligation_id:
                result.setdefault(item.obligation_id.removeprefix("OB-"), []).append(item)
        return result

    @staticmethod
    def _active_conditions(snapshot: ReviewSnapshot) -> dict[str, list[str]]:
        result: dict[str, list[str]] = {}
        for derivation in snapshot.derivations:
            active = set(derivation.condition_refs)
            active.update(
                condition.id
                for condition in snapshot.conditions
                if derivation.id in condition.supports and condition.status == ReviewStatus.verified
            )
            result[derivation.id] = sorted(active)
        return result

    @staticmethod
    def _nodes(snapshot: ReviewSnapshot) -> list[str]:
        return sorted(
            {
                *(item.id for item in snapshot.formulas),
                *(item.id for item in snapshot.conditions),
                *(item.id for item in snapshot.derivations),
                *snapshot.conclusion_ids,
                *(item.from_ref for item in snapshot.edges),
                *(item.to_ref for item in snapshot.edges),
            }
        )

    @staticmethod
    def _initial_states(snapshot: ReviewSnapshot, nodes: Sequence[str]) -> dict[str, ReviewState]:
        states = {item.id: item.state for item in snapshot.derivations}
        for condition in snapshot.conditions:
            mathematical = (
                condition.status
                if condition.kind
                in {
                    ConditionKind.mathematical,
                    ConditionKind.unit,
                }
                else ReviewStatus.unverified
            )
            physical = (
                condition.status
                if condition.kind
                in {
                    ConditionKind.physical,
                    ConditionKind.model,
                    ConditionKind.approximation,
                }
                else ReviewStatus.unverified
            )
            states[condition.id] = ReviewState(
                fidelity=ReviewStatus.verified
                if condition.source_span
                else ReviewStatus.unverified,
                mathematical=mathematical,
                physical=physical,
            )
        for object_id in nodes:
            states.setdefault(
                object_id,
                ReviewState(
                    fidelity=ReviewStatus.verified,
                    mathematical=ReviewStatus.unverified,
                    physical=ReviewStatus.unverified,
                ),
            )
        return states
