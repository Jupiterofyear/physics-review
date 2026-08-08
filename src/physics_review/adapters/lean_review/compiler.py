from __future__ import annotations

import hashlib
import re
from typing import Any

from physics_review.adapters.lean_review.declaration_emitter import LeanDeclarationEmitter
from physics_review.adapters.lean_review.strategy_assembler import (
    LeanStrategyAssembler,
    assemble_source,
)
from physics_review.contracts.formalization import (
    ConfirmedFormalization,
    FormalPropositionCandidate,
)
from physics_review.contracts.proof import ProofTask
from physics_review.domain.formal_ir import FormalIRParser
from physics_review.domain.math_ir import CompiledProposition, MathIRCompiler
from physics_review.domain.proof_task_templates import ProofTaskTemplates


class LeanCompiler:
    """Compile confirmed logical IR, with a typed math-ir-v2 path."""

    def __init__(
        self,
        ir_parser: FormalIRParser | None = None,
        math_compiler: MathIRCompiler | None = None,
    ) -> None:
        self._ir_parser = ir_parser or FormalIRParser()
        self._math_compiler = math_compiler or MathIRCompiler()
        self._task_templates = ProofTaskTemplates()

    def compile(
        self,
        confirmed: ConfirmedFormalization,
        *,
        toolchain_spec: dict[str, str] | None = None,
    ) -> list[ProofTask]:
        if confirmed.ir_version == "math-ir-v2":
            return self._compile_math(confirmed, toolchain_spec=toolchain_spec)
        return self._compile_legacy(confirmed, toolchain_spec=toolchain_spec)

    def _compile_math(
        self,
        confirmed: ConfirmedFormalization,
        *,
        toolchain_spec: dict[str, str] | None,
    ) -> list[ProofTask]:
        blocks = {item.logic_block_id: item for item in confirmed.confirmed_logic_blocks}
        tasks: list[ProofTask] = []
        task_block_ids: dict[str, str] = {}
        for proposition in confirmed.confirmed_propositions:
            block = blocks.get(proposition.logic_block_id)
            if block is None:
                raise ValueError(f"PROOF_UNKNOWN_LOGIC_BLOCK: {proposition.logic_block_id}")
            compiled = self._math_compiler.compile_proposition(
                proposition,
                confirmed.confirmed_symbols,
                confirmed.confirmed_expressions,
                confirmed.confirmed_conditions,
            )
            specs = self._task_templates.build(
                block.kind.value,
                proposition,
                compiled,
                block=block,
            )
            for spec in specs:
                suffix, task_kind, item = spec.suffix, spec.task_kind, spec.compiled
                task_id = (
                    f"TASK-{confirmed.formalization_version_id}-{item.proposition_id}-{suffix}"
                )
                theorem_name = self._theorem_name(task_id)
                declaration, statement = self._declaration(theorem_name, item)
                strategy_ir, strategy_source = self._strategy(item, task_kind)
                generated_source = self._source(declaration, strategy_source)
                task = ProofTask(
                    proof_task_id=task_id,
                    document_id=confirmed.document_id,
                    formalization_version_id=confirmed.formalization_version_id,
                    proposition_id=item.proposition_id,
                    theorem_name=theorem_name,
                    theorem_statement=statement,
                    theorem_declaration=declaration,
                    theorem_declaration_sha256=self._sha256(declaration),
                    proof_strategy_ir=strategy_ir,
                    proof_strategy_source=strategy_source,
                    generated_source=generated_source,
                    generated_source_sha256=self._sha256(generated_source),
                    dependency_proof_task_ids=[],
                    toolchain_spec=dict(toolchain_spec or {}),
                    task_kind=task_kind,
                    proof_level="mathematical",
                    diagnostics=list(spec.diagnostics),
                )
                tasks.append(task)
                task_block_ids[task_id] = block.logic_block_id
        return self._attach_dependencies(tasks, task_block_ids, blocks)

    @staticmethod
    def _math_task_specs(
        kind: str,
        proposition: FormalPropositionCandidate,
        compiled: CompiledProposition,
    ) -> list[tuple[str, str, CompiledProposition]]:
        return [
            (item.suffix, item.task_kind, item.compiled)
            for item in ProofTaskTemplates().build(kind, proposition, compiled)
        ]

    @staticmethod
    def _declaration(theorem_name: str, compiled: CompiledProposition) -> tuple[str, str]:
        emitted = LeanDeclarationEmitter().emit(theorem_name, compiled)
        return emitted.declaration, emitted.statement

    @classmethod
    def _strategy(cls, compiled: CompiledProposition, task_kind: str) -> tuple[dict[str, Any], str]:
        hypotheses = [name for name, _ in compiled.hypotheses]
        tactics: list[dict[str, Any]]
        if task_kind == "numeric-estimate":
            tactics = [{"name": "norm_num"}]
        elif "/" in compiled.goal:
            tactics = [
                {
                    "name": "field_simp",
                    "hypothesis_refs": hypotheses,
                    "on_remaining_goals": "ring",
                },
            ]
        elif "=" in compiled.goal and task_kind not in {
            "branch-coverage",
            "branch-exclusivity",
            "contradiction",
        }:
            tactics = [{"name": "ring"}]
        elif any(operator in compiled.goal for operator in ("≤", "<", "≥", ">")):
            tactics = [{"name": "linarith", "hypothesis_refs": hypotheses}]
        else:
            tactics = [{"name": "aesop"}]
        strategy = {"kind": "sequence", "tactics": tactics}
        emitted = LeanStrategyAssembler().emit(
            strategy,
            confirmed_hypotheses=hypotheses,
        )
        assert emitted is not None
        return strategy, emitted

    @staticmethod
    def _source(declaration: str, strategy_source: str) -> str:
        return assemble_source(declaration, strategy_source)

    def _compile_legacy(
        self,
        confirmed: ConfirmedFormalization,
        *,
        toolchain_spec: dict[str, str] | None,
    ) -> list[ProofTask]:
        blocks = {item.logic_block_id: item for item in confirmed.confirmed_logic_blocks}
        tasks: list[ProofTask] = []
        task_block_ids: dict[str, str] = {}
        for proposition in confirmed.confirmed_propositions:
            block = blocks.get(proposition.logic_block_id)
            if block is None:
                raise ValueError(f"PROOF_UNKNOWN_LOGIC_BLOCK: {proposition.logic_block_id}")
            ir = self._ir_parser.normalize(proposition.formal_ir)
            task_specs = self._task_specs(block.kind.value, proposition, block, ir)
            for suffix, task_kind, statement, proposition_id in task_specs:
                task_id = f"TASK-{confirmed.formalization_version_id}-{proposition_id}-{suffix}"
                theorem_name = self._theorem_name(task_id)
                generated_source = self._legacy_source(theorem_name, statement)
                task = ProofTask(
                    proof_task_id=task_id,
                    document_id=confirmed.document_id,
                    formalization_version_id=confirmed.formalization_version_id,
                    proposition_id=proposition_id,
                    theorem_name=theorem_name,
                    theorem_statement=statement,
                    generated_source=generated_source,
                    generated_source_sha256=self._sha256(generated_source),
                    dependency_proof_task_ids=[],
                    toolchain_spec=dict(toolchain_spec or {}),
                    task_kind=task_kind,
                    proof_level="propositional-only",
                )
                tasks.append(task)
                task_block_ids[task_id] = block.logic_block_id
        return self._attach_dependencies(tasks, task_block_ids, blocks)

    @staticmethod
    def _attach_dependencies(tasks, task_block_ids, blocks):
        task_ids_by_block: dict[str, list[str]] = {}
        for task_id, block_id in task_block_ids.items():
            task_ids_by_block.setdefault(block_id, []).append(task_id)
        result = []
        for task in tasks:
            block = blocks[task_block_ids[task.proof_task_id]]
            dependencies: list[str] = []
            for dependency_block_id in (
                block.child_logic_block_ids + block.referenced_logic_block_ids
            ):
                dependencies.extend(task_ids_by_block.get(dependency_block_id, []))
            result.append(
                task.model_copy(update={"dependency_proof_task_ids": sorted(set(dependencies))})
            )
        return result

    def _task_specs(self, kind: str, proposition: FormalPropositionCandidate, block, ir: dict):
        context = list(proposition.assumption_refs) + list(proposition.premise_formula_ids)
        conclusions = list(proposition.conclusion_formula_ids)
        if kind == "branching":
            branches = (
                list(ir.get("branches", [])) or list(block.child_logic_block_ids) or conclusions
            )
            coverage = self._implication(context, [" ∨ ".join(branches)])
            specs = [
                ("coverage", "branch-coverage", coverage, proposition.proposition_id + ":coverage")
            ]
            if ir.get("mutually_exclusive") and len(branches) > 1:
                for index, left in enumerate(branches):
                    for right in branches[index + 1 :]:
                        specs.append(
                            (
                                f"mutex-{index}-{branches.index(right)}",
                                "branch-exclusivity",
                                f"{' ∧ '.join(context) if context else 'Γ'} → ¬({left} ∧ {right})",
                                proposition.proposition_id
                                + f":mutex:{index}:{branches.index(right)}",
                            )
                        )
            return specs
        if kind == "contradiction":
            target = conclusions[0] if conclusions else str(ir.get("conclusion", "C"))
            return [
                (
                    "contradiction",
                    "contradiction",
                    f"{self._context(context)} ∧ ¬{target} → False",
                    proposition.proposition_id,
                )
            ]
        if kind in {"equivalence", "model-replacement"}:
            left = str(ir.get("left", conclusions[0] if conclusions else "A"))
            right = str(ir.get("right", conclusions[1] if len(conclusions) > 1 else "B"))
            return [
                (
                    "equivalence",
                    kind,
                    f"{self._context(context)} → ({left} ↔ {right})",
                    proposition.proposition_id,
                )
            ]
        if kind == "approximation":
            expression = str(ir.get("expression", "A ≈ B"))
            tolerance = str(ir.get("tolerance", "ε"))
            return [
                (
                    "approximation",
                    kind,
                    f"{self._context(context)} → ({expression} ≤ {tolerance})",
                    proposition.proposition_id,
                )
            ]
        if kind == "numeric-estimate":
            expression = str(ir.get("expression", conclusions[0] if conclusions else "estimate"))
            return [
                (
                    "numeric",
                    kind,
                    f"{self._context(context)} → {expression}",
                    proposition.proposition_id,
                )
            ]
        return [("main", kind, self._implication(context, conclusions), proposition.proposition_id)]

    @staticmethod
    def _context(items: list[str]) -> str:
        return " ∧ ".join(items) if items else "Γ"

    def _implication(self, context: list[str], conclusions: list[str]) -> str:
        if not conclusions:
            raise ValueError("PROOF_EMPTY_CONCLUSION")
        return f"{self._context(context)} → {' ∧ '.join(conclusions)}"

    @staticmethod
    def _theorem_name(task_id: str) -> str:
        value = re.sub(r"[^A-Za-z0-9_]+", "_", task_id).strip("_")
        return "formalized_" + (value[:100] or "task")

    @classmethod
    def _legacy_source(cls, theorem_name: str, statement: str) -> str:
        atoms = sorted(set(re.findall(r"[A-Za-z][A-Za-z0-9_.:+\-]*", statement)) - {"False"})
        names = []
        for atom in atoms:
            name = cls._lean_name(atom)
            if name not in names:
                names.append(name)
        arguments = " ".join(f"({name} : Prop)" for name in names)
        lean_statement = cls._lean_expression(statement)
        return (
            f"import Mathlib.Tactic\n\n"
            f"theorem {theorem_name} {arguments} : {lean_statement} := by\n  aesop\n"
        )

    @staticmethod
    def _lean_name(value: str) -> str:
        value = re.sub(r"[^A-Za-z0-9_]+", "_", value)
        if not value or value[0].isdigit():
            value = "p_" + value
        return "p_" + value

    @classmethod
    def _lean_expression(cls, statement: str) -> str:
        result = statement.replace("Γ", "True").replace("False", "False")
        result = result.replace("→", " → ").replace("↔", " ↔ ")
        tokens = re.findall(r"[A-Za-z][A-Za-z0-9_.:+\-]*", result)
        for token in sorted(set(tokens), key=len, reverse=True):
            if token in {"True", "False"}:
                continue
            result = re.sub(
                rf"(?<![A-Za-z0-9_]){re.escape(token)}(?![A-Za-z0-9_])",
                cls._lean_name(token),
                result,
            )
        return result

    @staticmethod
    def _sha256(value: str) -> str:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()
