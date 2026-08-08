import re
from collections.abc import Iterable
from typing import Any

from physics_review.contracts.formalization import (
    CandidateValidationReport,
    FormalizationCandidateSet,
    LogicBlockKind,
    MechanicalDiagnostic,
)
from physics_review.contracts.source import SourceIndex
from physics_review.domain.formal_graph import derive_dependency_graph
from physics_review.domain.formal_ir import FormalIRParser
from physics_review.domain.math_ir import (
    ExpressionResult,
    MathIRCompiler,
    MathIRValidationError,
    canonical_math_ir,
)
from physics_review.domain.versioning import content_hash


class FormalizationCandidateValidator:
    def __init__(self, ir_parser: FormalIRParser | None = None) -> None:
        self._ir_parser = ir_parser or FormalIRParser()

    def validate(
        self,
        candidate_set: FormalizationCandidateSet,
        source_index: SourceIndex,
    ) -> CandidateValidationReport:
        errors: list[MechanicalDiagnostic] = []
        warnings: list[MechanicalDiagnostic] = []
        if candidate_set.document_id != source_index.document_id:
            errors.append(
                self._error(
                    "CANDIDATE_DOCUMENT_MISMATCH",
                    "document_id does not match source index",
                    "document_id",
                )
            )
        if candidate_set.source_index_version != source_index.source_index_version:
            errors.append(
                self._error(
                    "CANDIDATE_SOURCE_INDEX_VERSION_MISMATCH",
                    "candidate uses a stale source index",
                    "source_index_version",
                )
            )
        source_object_ids = {item.object_id for item in source_index.source_objects}
        formula_ids = {item.id for item in source_index.formulas}
        block_ids = [item.logic_block_id for item in candidate_set.logic_blocks]
        condition_ids = [item.condition_id for item in candidate_set.conditions]
        symbol_ids = [item.symbol_id for item in candidate_set.symbol_interpretations]
        proposition_ids = [item.proposition_id for item in candidate_set.formal_propositions]
        expression_ids = [item.expression_id for item in candidate_set.math_expressions]
        self._duplicate_errors(block_ids, "logic_block_id", errors)
        self._duplicate_errors(condition_ids, "condition_id", errors)
        self._duplicate_errors(symbol_ids, "symbol_id", errors)
        self._duplicate_errors(proposition_ids, "proposition_id", errors)
        self._duplicate_errors(expression_ids, "expression_id", errors)
        if not candidate_set.logic_blocks:
            errors.append(
                self._error(
                    "CANDIDATE_EMPTY_LOGIC_BLOCKS",
                    "formalization candidate set has no logic blocks",
                    "logic_blocks",
                )
            )
        block_set = set(block_ids)
        condition_set = set(condition_ids)
        symbol_set = set(symbol_ids)
        proposition_set = set(proposition_ids)
        expression_set = set(expression_ids)
        for index, block in enumerate(candidate_set.logic_blocks):
            path = f"logic_blocks[{index}]"
            self._known(
                block.source_object_ids,
                source_object_ids,
                "CANDIDATE_UNKNOWN_SOURCE_OBJECT",
                path,
                errors,
            )
            self._known(
                block.premise_formula_ids, formula_ids, "CANDIDATE_UNKNOWN_FORMULA", path, errors
            )
            self._known(
                block.conclusion_formula_ids, formula_ids, "CANDIDATE_UNKNOWN_FORMULA", path, errors
            )
            self._known(
                block.condition_ids, condition_set, "CANDIDATE_UNKNOWN_CONDITION", path, errors
            )
            self._known(
                block.child_logic_block_ids,
                block_set,
                "CANDIDATE_UNKNOWN_LOGIC_BLOCK",
                path,
                errors,
            )
            self._known(
                block.referenced_logic_block_ids,
                block_set,
                "CANDIDATE_UNKNOWN_LOGIC_BLOCK",
                path,
                errors,
            )
            self._known(
                block.formal_proposition_ids,
                proposition_set,
                "CANDIDATE_UNKNOWN_PROPOSITION",
                path,
                errors,
            )
            if (
                not block.conclusion_formula_ids
                and not block.formal_proposition_ids
                and not block.child_logic_block_ids
            ):
                errors.append(
                    self._error("CANDIDATE_EMPTY_CONCLUSION", "logic block has no conclusion", path)
                )
            if block.mutually_exclusive and block.kind != LogicBlockKind.branching:
                errors.append(
                    self._error(
                        "CANDIDATE_BRANCH_METADATA_INVALID",
                        "mutually_exclusive is only valid for branching blocks",
                        path,
                    )
                )
        for index, symbol in enumerate(candidate_set.symbol_interpretations):
            path = f"symbol_interpretations[{index}]"
            self._known(
                symbol.source_object_ids,
                source_object_ids,
                "CANDIDATE_UNKNOWN_SOURCE_OBJECT",
                path,
                errors,
            )
            if symbol.scope_logic_block_id not in block_set:
                errors.append(
                    self._error("CANDIDATE_SCOPE_UNKNOWN", "symbol scope does not exist", path)
                )
            if candidate_set.ir_version == "math-ir-v2":
                if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", symbol.formal_name):
                    errors.append(
                        self._error(
                            "LEAN_EMIT_UNSAFE_IDENTIFIER",
                            "formal_name must be an ASCII Lean identifier",
                            f"{path}.formal_name",
                        )
                    )
                if symbol.quantifier not in {"forall", "exists", "fixed"}:
                    errors.append(
                        self._error(
                            "MATH_IR_UNSUPPORTED_QUANTIFIER",
                            "math-ir-v2 symbol quantifier is unsupported",
                            f"{path}.quantifier",
                        )
                    )
                if symbol.type_ir is None:
                    errors.append(
                        self._error(
                            "MATH_IR_TYPE_REQUIRED",
                            "math-ir-v2 symbol requires type_ir",
                            f"{path}.type_ir",
                        )
                    )
                if symbol.dimension_ir is None:
                    errors.append(
                        self._error(
                            "MATH_IR_DIMENSION_UNKNOWN",
                            "math-ir-v2 symbol requires explicit dimension_ir; use {} for dimensionless",
                            f"{path}.dimension_ir",
                        )
                    )
        for index, condition in enumerate(candidate_set.conditions):
            path = f"conditions[{index}]"
            self._known(
                condition.source_object_ids,
                source_object_ids,
                "CANDIDATE_UNKNOWN_SOURCE_OBJECT",
                path,
                errors,
            )
            if condition.scope_logic_block_id not in block_set:
                errors.append(
                    self._error("CANDIDATE_SCOPE_UNKNOWN", "condition scope does not exist", path)
                )
            self._known(
                condition.required_by_ids,
                block_set | proposition_set,
                "CANDIDATE_UNKNOWN_REQUIRED_BY",
                path,
                errors,
            )
            if condition.origin.value == "mechanical-derived":
                warnings.append(
                    self._warning(
                        "CANDIDATE_MECHANICAL_CONDITION", "condition was derived mechanically", path
                    )
                )
            if candidate_set.ir_version == "math-ir-v2":
                if condition.predicate_ir is None:
                    errors.append(
                        self._error(
                            "MATH_IR_PREDICATE_REQUIRED",
                            "math-ir-v2 condition requires predicate_ir",
                            path,
                        )
                    )
                else:
                    try:
                        condition_compiler = MathIRCompiler()
                        condition_compiler.normalizer.normalize_formula(
                            condition.predicate_ir, path=f"{path}.predicate_ir"
                        )
                        condition_compiler.check_formula(
                            condition.predicate_ir,
                            candidate_set.symbol_interpretations,
                            candidate_set.math_expressions,
                            candidate_set.conditions,
                        )
                    except MathIRValidationError as exc:
                        errors.append(self._error(exc.code, str(exc), exc.path))
        normalized_math_ir_hashes: dict[str, str] = {}
        inferred_types: dict[str, str] = {}
        inferred_dimensions: dict[str, dict[str, Any]] = {}
        well_definedness_obligations: list[dict[str, object]] = []
        if candidate_set.ir_version == "math-ir-v2":
            try:
                MathIRCompiler().validate_symbols(candidate_set.symbol_interpretations)
            except MathIRValidationError as exc:
                errors.append(self._error(exc.code, str(exc), exc.path))
            for index, expression in enumerate(candidate_set.math_expressions):
                path = f"math_expressions[{index}]"
                self._known(
                    expression.source_object_ids,
                    source_object_ids,
                    "CANDIDATE_UNKNOWN_SOURCE_OBJECT",
                    path,
                    errors,
                )
                self._known(
                    expression.source_formula_ids,
                    formula_ids,
                    "CANDIDATE_UNKNOWN_FORMULA",
                    path,
                    errors,
                )
                try:
                    compiler = MathIRCompiler()
                    if expression.role == "predicate":
                        result: Any = compiler.check_formula(
                            expression.math_ir,
                            candidate_set.symbol_interpretations,
                            candidate_set.math_expressions,
                            candidate_set.conditions,
                        )
                    else:
                        result = compiler.check_expression(
                            expression.math_ir, candidate_set.symbol_interpretations
                        )
                    normalized = (
                        compiler.normalizer.normalize_formula(expression.math_ir, path=path)
                        if expression.role == "predicate"
                        else compiler.normalizer.normalize_expression(expression.math_ir, path=path)
                    )
                    normalized_math_ir_hashes[expression.expression_id] = content_hash(
                        normalized, prefix="MATH-"
                    )
                    if isinstance(result, ExpressionResult):
                        inferred_types[expression.expression_id] = result.type_info.lean()
                        if result.dimension is not None:
                            inferred_dimensions[expression.expression_id] = result.dimension
                except MathIRValidationError as exc:
                    errors.append(self._error(exc.code, str(exc), exc.path))
            if not candidate_set.math_expressions:
                warnings.append(
                    self._warning(
                        "MATH_IR_NO_EXPRESSION_REGISTRY",
                        "math-ir-v2 candidate has no shared expression registry; only registered predicates can enter a mathematical proposition",
                        "math_expressions",
                    )
                )
        normalized_ir_hashes: dict[str, str] = {}
        for index, proposition in enumerate(candidate_set.formal_propositions):
            path = f"formal_propositions[{index}]"
            if proposition.logic_block_id not in block_set:
                errors.append(
                    self._error(
                        "CANDIDATE_UNKNOWN_LOGIC_BLOCK",
                        "proposition logic block does not exist",
                        path,
                    )
                )
            self._known(
                proposition.quantified_symbol_ids,
                symbol_set,
                "CANDIDATE_UNKNOWN_SYMBOL",
                path,
                errors,
            )
            self._known(
                proposition.assumption_refs,
                condition_set,
                "CANDIDATE_UNKNOWN_CONDITION",
                path,
                errors,
            )
            self._known(
                proposition.premise_formula_ids,
                formula_ids,
                "CANDIDATE_UNKNOWN_FORMULA",
                path,
                errors,
            )
            self._known(
                proposition.conclusion_formula_ids,
                formula_ids,
                "CANDIDATE_UNKNOWN_FORMULA",
                path,
                errors,
            )
            self._known(
                proposition.source_object_ids,
                source_object_ids,
                "CANDIDATE_UNKNOWN_SOURCE_OBJECT",
                path,
                errors,
            )
            branch_ids = [item.branch_id for item in proposition.branch_cases]
            self._duplicate_errors(branch_ids, "branch_id", errors)
            for branch_index, branch in enumerate(proposition.branch_cases):
                branch_path = f"{path}.branch_cases[{branch_index}]"
                self._known(
                    [branch.condition_expression_id],
                    expression_set,
                    "CANDIDATE_UNKNOWN_EXPRESSION",
                    branch_path,
                    errors,
                )
                if branch.conclusion_expression_id is not None:
                    self._known(
                        [branch.conclusion_expression_id],
                        expression_set,
                        "CANDIDATE_UNKNOWN_EXPRESSION",
                        branch_path,
                        errors,
                    )
                for expression_id in filter(
                    None,
                    [branch.condition_expression_id, branch.conclusion_expression_id],
                ):
                    branch_expression = next(
                        (
                            item
                            for item in candidate_set.math_expressions
                            if item.expression_id == expression_id
                        ),
                        None,
                    )
                    if branch_expression is not None and branch_expression.role != "predicate":
                        errors.append(
                            self._error(
                                "MATH_IR_BRANCH_EXPRESSION_NOT_PREDICATE",
                                "branch condition and conclusion references must point to predicate expressions",
                                branch_path,
                            )
                        )
            if not proposition.conclusion_formula_ids:
                errors.append(
                    self._error(
                        "CANDIDATE_EMPTY_CONCLUSION",
                        "formal proposition has no conclusion formula",
                        path,
                    )
                )
            try:
                if candidate_set.ir_version == "math-ir-v2":
                    compiler = MathIRCompiler()
                    normalized = compiler.normalizer.normalize(proposition.formal_ir)  # type: ignore[arg-type]
                    self._validate_math_references(
                        proposition,
                        candidate_set.math_expressions,
                        candidate_set.conditions,
                        errors,
                        path,
                    )
                    compiled_proposition = compiler.analyze_proposition(
                        proposition,
                        candidate_set.symbol_interpretations,
                        candidate_set.math_expressions,
                        candidate_set.conditions,
                    )
                    unresolved_ids = {
                        id(item) for item in compiled_proposition.unresolved_obligations
                    }
                    for item in compiled_proposition.obligations:
                        discharged_by = self._matching_condition_id(
                            item.predicate_ir, candidate_set.conditions
                        )
                        well_definedness_obligations.append(
                            {
                                "proposition_id": proposition.proposition_id,
                                "kind": item.kind,
                                "predicate_ir": item.predicate_ir,
                                "predicate_text": item.predicate_text,
                                "path": item.path,
                                "discharged_by_condition_id": discharged_by,
                                "unresolved": id(item) in unresolved_ids,
                            }
                        )
                    for item in compiled_proposition.unresolved_obligations:
                        errors.append(
                            self._error(
                                "MATH_IR_DIFFERENTIABILITY_UNDISCHARGED"
                                if item.kind == "differentiability"
                                else "MATH_IR_DIVISION_DOMAIN_UNDISCHARGED",
                                item.predicate_text,
                                item.path,
                            )
                        )
                    matching_block = next(
                        (
                            item
                            for item in candidate_set.logic_blocks
                            if item.logic_block_id == proposition.logic_block_id
                        ),
                        None,
                    )
                    if (
                        matching_block is not None
                        and matching_block.kind == LogicBlockKind.branching
                        and len(compiled_proposition.branch_goals) >= 2
                        and (
                            not compiled_proposition.branch_cases
                            or any(
                                item.conclusion is None
                                for item in compiled_proposition.branch_cases
                            )
                        )
                    ):
                        warnings.append(
                            self._warning(
                                "MATH_IR_BRANCH_CONCLUSION_MISSING",
                                "branch coverage/exclusivity can be generated, but no complete B_i -> C_i mapping was supplied",
                                f"{path}.branch_cases",
                            )
                        )
                    normalized_ir_hashes[proposition.proposition_id] = content_hash(
                        normalized, prefix="IR-"
                    )
                else:
                    normalized_ir_hashes[proposition.proposition_id] = content_hash(
                        self._ir_parser.normalize(proposition.formal_ir), prefix="IR-"
                    )
            except (ValueError, MathIRValidationError) as exc:
                code = getattr(exc, "code", "FORMAL_IR_INVALID")
                errors.append(self._error(code, str(exc), getattr(exc, "path", path)))
        graph = derive_dependency_graph(candidate_set)
        known_graph_nodes = source_object_ids | formula_ids | condition_set | block_set
        for edge in graph.edges:
            if edge.source_id not in known_graph_nodes or edge.target_id not in known_graph_nodes:
                errors.append(
                    self._error(
                        "CANDIDATE_GRAPH_DANGLING",
                        "derived dependency edge has an unknown endpoint",
                        "derived_dependency_graph",
                    )
                )
        if len(graph.topological_order) != len(graph.nodes):
            errors.append(
                self._error(
                    "CANDIDATE_GRAPH_CYCLE",
                    "derived dependency graph contains a cycle",
                    "derived_dependency_graph",
                )
            )
        return CandidateValidationReport(
            candidate_set_id=candidate_set.candidate_set_id,
            valid=not errors,
            errors=errors,
            warnings=warnings,
            derived_dependency_graph=graph,
            normalized_formal_ir_hashes=normalized_ir_hashes,
            normalized_math_ir_hashes=normalized_math_ir_hashes,
            inferred_types=inferred_types,
            inferred_dimensions=inferred_dimensions,
            well_definedness_obligations=well_definedness_obligations,
        )

    @staticmethod
    def _matching_condition_id(predicate_ir, conditions) -> str | None:
        try:
            target = canonical_math_ir(predicate_ir)
        except MathIRValidationError:
            return None
        for condition in conditions:
            if condition.predicate_ir is None:
                continue
            try:
                if canonical_math_ir(condition.predicate_ir) == target:
                    return condition.condition_id
            except MathIRValidationError:
                continue
        return None

    @staticmethod
    def _validate_math_references(
        proposition,
        expressions,
        conditions,
        errors: list[MechanicalDiagnostic],
        path: str,
    ) -> None:
        if not isinstance(proposition.formal_ir, dict):
            return
        expression_by_id = {item.expression_id: item for item in expressions}
        condition_ids = {item.condition_id for item in conditions}
        expression_refs, referenced_condition_ids = FormalizationCandidateValidator._collect_refs(
            proposition.formal_ir
        )
        assumption_refs = set(proposition.assumption_refs)
        missing_assumptions = referenced_condition_ids - assumption_refs
        unused_assumptions = assumption_refs - referenced_condition_ids
        if missing_assumptions:
            errors.append(
                FormalizationCandidateValidator._error(
                    "MATH_IR_ASSUMPTION_REFERENCE_MISMATCH",
                    "formal_ir references conditions that are not listed in assumption_refs: "
                    + ", ".join(sorted(missing_assumptions)),
                    path,
                )
            )
        if unused_assumptions:
            errors.append(
                FormalizationCandidateValidator._error(
                    "MATH_IR_ASSUMPTION_REFERENCE_MISMATCH",
                    "assumption_refs contains conditions not referenced by formal_ir: "
                    + ", ".join(sorted(unused_assumptions)),
                    path,
                )
            )
        listed_formula_ids = set(proposition.premise_formula_ids) | set(
            proposition.conclusion_formula_ids
        )
        for expression_id in sorted(expression_refs):
            expression = expression_by_id.get(expression_id)
            if expression is None:
                continue
            if (
                expression.source_formula_ids
                and listed_formula_ids
                and not set(expression.source_formula_ids) & listed_formula_ids
            ):
                errors.append(
                    FormalizationCandidateValidator._error(
                        "MATH_IR_SOURCE_REFERENCE_MISMATCH",
                        f"expression {expression_id} is not sourced by proposition formulas",
                        path,
                    )
                )
        for condition_id in sorted(referenced_condition_ids):
            if condition_id not in condition_ids:
                continue

    @staticmethod
    def _collect_refs(node) -> tuple[set[str], set[str]]:
        expression_refs: set[str] = set()
        condition_refs: set[str] = set()
        if isinstance(node, dict):
            if node.get("node") == "predicate_ref" and isinstance(node.get("expression_ref"), str):
                expression_refs.add(node["expression_ref"])
            if node.get("node") == "condition_ref" and isinstance(node.get("condition_id"), str):
                condition_refs.add(node["condition_id"])
            for value in node.values():
                child_expressions, child_conditions = FormalizationCandidateValidator._collect_refs(
                    value
                )
                expression_refs.update(child_expressions)
                condition_refs.update(child_conditions)
        elif isinstance(node, list):
            for item in node:
                child_expressions, child_conditions = FormalizationCandidateValidator._collect_refs(
                    item
                )
                expression_refs.update(child_expressions)
                condition_refs.update(child_conditions)
        return expression_refs, condition_refs

    @staticmethod
    def _duplicate_errors(
        values: list[str], label: str, errors: list[MechanicalDiagnostic]
    ) -> None:
        seen: set[str] = set()
        for value in values:
            if value in seen:
                errors.append(
                    MechanicalDiagnostic(
                        code="CANDIDATE_DUPLICATE_ID",
                        message=f"duplicate {label}: {value}",
                        path=label,
                    )
                )
            seen.add(value)

    @staticmethod
    def _known(
        values: Iterable[str],
        known: set[str],
        code: str,
        path: str,
        errors: list[MechanicalDiagnostic],
    ) -> None:
        for value in values:
            if value not in known:
                errors.append(
                    MechanicalDiagnostic(
                        code=code, message=f"unknown reference: {value}", path=path
                    )
                )

    @staticmethod
    def _error(code: str, message: str, path: str) -> MechanicalDiagnostic:
        return MechanicalDiagnostic(
            code=code, message=message, path=path, severity="error", retryable=True
        )

    @staticmethod
    def _warning(code: str, message: str, path: str) -> MechanicalDiagnostic:
        return MechanicalDiagnostic(
            code=code, message=message, path=path, severity="warning", retryable=False
        )


CandidateValidationRules = FormalizationCandidateValidator
