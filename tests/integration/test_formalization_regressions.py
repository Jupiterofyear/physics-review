import base64
import hashlib
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from physics_review.adapters.annotation_markdown import MarkdownAnnotationRenderer
from physics_review.adapters.formula_scanner import MarkdownFormulaScanner
from physics_review.adapters.ingest_markdown import Base64MarkdownReader, MarkdownBlockParser
from physics_review.adapters.lean_review.compiler import LeanCompiler
from physics_review.adapters.lean_review.task_runner import LeanTaskRunner
from physics_review.application.create_formalization_candidates import (
    CreateFormalizationCandidates,
)
from physics_review.application.create_review_cards import CreateReviewCards
from physics_review.application.import_document import ImportDocument
from physics_review.application.render_annotated_copy import RenderAnnotatedCopy
from physics_review.bootstrap import create_runtime
from physics_review.config import RuntimeConfig
from physics_review.contracts.annotation import Annotation
from physics_review.contracts.document import DocumentSource
from physics_review.contracts.formalization import (
    ConditionCandidate,
    ConditionKind,
    ConditionOrigin,
    ConfirmedFormalization,
    FormalizationCandidateSet,
    FormalPropositionCandidate,
    HumanSemanticDecision,
    LogicBlockCandidate,
    LogicBlockKind,
    MathExpressionCandidate,
    SemanticDecisionAction,
    SymbolInterpretationCandidate,
)
from physics_review.contracts.proof import ProofEvidence, ProofTask
from physics_review.domain.candidate_validation import FormalizationCandidateValidator
from physics_review.domain.proof_status import current_evidence


class StaticFormalizationProvider:
    enabled = True

    def __init__(self, candidate_factory) -> None:
        self._candidate_factory = candidate_factory

    def propose(self, request):
        return self._candidate_factory(request)


def test_math_ir_v2_validation_never_falls_back_to_logic_ir_v1(tmp_path: Path) -> None:
    runtime, aggregate = _import(tmp_path)
    source_index = runtime.repository.get_source_index(aggregate.document.id)
    invalid_v2 = FormalizationCandidateSet(
        candidate_set_id="CSET-V2-INVALID",
        document_id=aggregate.document.id,
        source_index_version=source_index.source_index_version,
        ir_version="math-ir-v2",
        prompt_version="formalization-v2",
        provider="fixed-test-provider",
        model="fixed-json",
    )
    fallback_v1 = invalid_v2.model_copy(update={"ir_version": "logic-ir-v1"})
    responses = iter([invalid_v2, fallback_v1])
    with pytest.raises(ValueError, match=r"AI_IR_VERSION_MISMATCH path=\$\.ir_version"):
        CreateFormalizationCandidates(
            runtime.repository,
            StaticFormalizationProvider(lambda request: next(responses)),
        ).execute(aggregate.document.id, max_retries=1)


def test_injected_formalization_provider_does_not_require_external_client(tmp_path: Path) -> None:
    provider = object()
    runtime = create_runtime(
        tmp_path / "review.db",
        config=RuntimeConfig(ai_enabled=True),
        formalization_provider=provider,
    )
    assert runtime.formalization_provider is provider


def _import(tmp_path: Path, content: bytes = b"# title\n\n$x=1$\n"):
    runtime = create_runtime(tmp_path / "review.db")
    aggregate = ImportDocument(
        Base64MarkdownReader(),
        MarkdownBlockParser(),
        MarkdownFormulaScanner(),
        runtime.repository,
    ).execute(
        DocumentSource(
            source_name="sample.md",
            content_base64=base64.b64encode(content).decode("ascii"),
        )
    )
    return runtime, aggregate


def _candidate(request, source_object_id: str, formula_id: str) -> FormalizationCandidateSet:
    block = LogicBlockCandidate(
        logic_block_id="LB-1",
        kind=LogicBlockKind.linear,
        source_object_ids=[source_object_id],
        conclusion_formula_ids=[formula_id],
        formal_proposition_ids=["PROP-1"],
    )
    proposition = FormalPropositionCandidate(
        proposition_id="PROP-1",
        logic_block_id="LB-1",
        relation_kind="implication",
        formal_ir={"operator": "implication", "left": "A", "right": "C"},
        conclusion_formula_ids=[formula_id],
        source_object_ids=[source_object_id],
    )
    return FormalizationCandidateSet(
        candidate_set_id="CSET-1",
        document_id=request.document_id,
        source_index_version=request.source_index_version,
        prompt_version=request.prompt_version,
        ir_version="logic-ir-v1",
        provider="test",
        model="test",
        logic_blocks=[block],
        formal_propositions=[proposition],
    )


def test_source_index_rejects_tampered_normalized_text(tmp_path: Path) -> None:
    runtime, aggregate = _import(tmp_path)
    source_index = runtime.repository.get_source_index(aggregate.document.id)
    payload = source_index.model_dump(mode="json")
    payload["source_snapshot"]["normalized_text"] = "tampered"
    with pytest.raises(ValueError, match="SOURCE_NORMALIZED_TEXT_HASH_MISMATCH"):
        type(source_index).model_validate(payload)


def test_invalid_candidate_never_creates_review_cards(tmp_path: Path) -> None:
    runtime, aggregate = _import(tmp_path)
    source_index = runtime.repository.get_source_index(aggregate.document.id)
    block_object = next(
        item for item in source_index.source_objects if item.kind.value == "paragraph"
    )

    def invalid(request):
        value = _candidate(request, block_object.object_id, "UNKNOWN-FORMULA")
        return value

    with pytest.raises(ValueError, match="AI_CANDIDATE_MECHANICALLY_INVALID"):
        CreateFormalizationCandidates(
            runtime.repository,
            StaticFormalizationProvider(invalid),
        ).execute(aggregate.document.id, ir_version="logic-ir-v1", max_retries=0)
    _, report = runtime.repository.get_current_formalization_candidate_set(aggregate.document.id)
    assert not report.valid
    with pytest.raises(ValueError, match="REVIEW_QUEUE_CANDIDATE_INVALID"):
        CreateReviewCards(runtime.repository).execute(aggregate.document.id)
    assert runtime.repository.get_review_cards(aggregate.document.id) == []


def test_candidate_dependency_cycle_is_rejected(tmp_path: Path) -> None:
    runtime, aggregate = _import(tmp_path)
    source_index = runtime.repository.get_source_index(aggregate.document.id)
    source_object_id = next(
        item.object_id for item in source_index.source_objects if item.kind.value == "paragraph"
    )
    formula_id = source_index.formulas[0].id
    base = _candidate(
        type(
            "Request",
            (),
            {
                "document_id": aggregate.document.id,
                "source_index_version": source_index.source_index_version,
                "prompt_version": "test",
            },
        )(),
        source_object_id,
        formula_id,
    )
    blocks = [
        base.logic_blocks[0].model_copy(
            update={"logic_block_id": "LB-A", "child_logic_block_ids": ["LB-B"]}
        ),
        base.logic_blocks[0].model_copy(
            update={"logic_block_id": "LB-B", "child_logic_block_ids": ["LB-A"]}
        ),
    ]
    candidate = base.model_copy(update={"logic_blocks": blocks})
    report = FormalizationCandidateValidator().validate(candidate, source_index)
    assert not report.valid
    assert any(item.code == "CANDIDATE_GRAPH_CYCLE" for item in report.errors)


def test_current_evidence_filters_old_source_hash() -> None:
    task = ProofTask(
        proof_task_id="TASK-1",
        document_id="DOC-1",
        formalization_version_id="FORM-1",
        proposition_id="PROP-1",
        theorem_name="theorem_1",
        theorem_statement="A -> A",
        generated_source="theorem theorem_1 : True := by trivial",
        generated_source_sha256=hashlib.sha256(
            b"theorem theorem_1 : True := by trivial"
        ).hexdigest(),
        task_kind="linear",
    )
    common = {
        "proof_task_id": task.proof_task_id,
        "document_id": task.document_id,
        "formalization_version_id": task.formalization_version_id,
        "proposition_id": task.proposition_id,
        "runner": "test",
        "lean_version": "unknown",
        "mathlib_version": "unknown",
        "project_version": "unknown",
        "exit_code": 0,
        "duration_ms": 0,
        "created_at": datetime.now(timezone.utc),
    }
    current = ProofEvidence(
        proof_evidence_id="E-CURRENT",
        generated_source_sha256=task.generated_source_sha256,
        status="proved",
        **common,
    )
    old = ProofEvidence(
        proof_evidence_id="E-OLD",
        generated_source_sha256="b" * 64,
        status="proved",
        **common,
    )
    assert current_evidence([old, current], [task], "FORM-1") == [current]


def test_old_version_evidence_is_rendered_as_stale(tmp_path: Path) -> None:
    runtime, aggregate = _import(tmp_path)
    source_index = runtime.repository.get_source_index(aggregate.document.id)
    source_object_id = next(
        item.object_id for item in source_index.source_objects if item.kind.value == "paragraph"
    )
    formula_id = source_index.formulas[0].id
    block = LogicBlockCandidate(
        logic_block_id="LB-1",
        kind=LogicBlockKind.linear,
        source_object_ids=[source_object_id],
        conclusion_formula_ids=[formula_id],
    )
    proposition = FormalPropositionCandidate(
        proposition_id="PROP-1",
        logic_block_id="LB-1",
        relation_kind="implication",
        formal_ir={"operator": "implication", "left": "A", "right": "C"},
        conclusion_formula_ids=[formula_id],
        source_object_ids=[source_object_id],
    )
    confirmed = ConfirmedFormalization(
        formalization_version_id="FORM-CURRENT",
        document_id=aggregate.document.id,
        source_index_version=source_index.source_index_version,
        ir_version="logic-ir-v1",
        confirmed_logic_blocks=[block],
        confirmed_propositions=[proposition],
        canonical_sha256="a" * 64,
    )
    generated_source = "theorem current : True := by trivial"
    task = ProofTask(
        proof_task_id="TASK-CURRENT",
        document_id=aggregate.document.id,
        formalization_version_id=confirmed.formalization_version_id,
        proposition_id=proposition.proposition_id,
        theorem_name="current",
        theorem_statement="True",
        generated_source=generated_source,
        generated_source_sha256=hashlib.sha256(generated_source.encode("utf-8")).hexdigest(),
        task_kind="linear",
    )
    old_evidence = ProofEvidence(
        proof_evidence_id="EVID-OLD",
        proof_task_id="TASK-OLD",
        document_id=aggregate.document.id,
        formalization_version_id="FORM-OLD",
        proposition_id=proposition.proposition_id,
        generated_source_sha256="b" * 64,
        runner="test",
        lean_version="unknown",
        mathlib_version="unknown",
        project_version="unknown",
        status="proved",
        exit_code=0,
        duration_ms=0,
        created_at=datetime.now(timezone.utc),
    )
    annotations = RenderAnnotatedCopy._annotations(source_index, confirmed, [task], [old_evidence])
    assert annotations[0].status == "stale"


def test_lean_compilation_is_deterministic(tmp_path: Path) -> None:
    runtime, aggregate = _import(tmp_path)
    source_index = runtime.repository.get_source_index(aggregate.document.id)
    source_object_id = next(
        item.object_id for item in source_index.source_objects if item.kind.value == "paragraph"
    )
    formula_id = source_index.formulas[0].id
    confirmed = ConfirmedFormalization(
        formalization_version_id="FORM-1",
        document_id=aggregate.document.id,
        source_index_version=source_index.source_index_version,
        ir_version="logic-ir-v1",
        confirmed_logic_blocks=[
            LogicBlockCandidate(
                logic_block_id="LB-1",
                kind=LogicBlockKind.linear,
                source_object_ids=[source_object_id],
                conclusion_formula_ids=[formula_id],
            )
        ],
        confirmed_propositions=[
            FormalPropositionCandidate(
                proposition_id="PROP-1",
                logic_block_id="LB-1",
                relation_kind="implication",
                formal_ir={"operator": "implication", "left": "A", "right": "C"},
                conclusion_formula_ids=[formula_id],
                source_object_ids=[source_object_id],
            )
        ],
        canonical_sha256="a" * 64,
    )
    first = LeanCompiler().compile(confirmed, toolchain_spec={"runner": "test"})
    second = LeanCompiler().compile(confirmed, toolchain_spec={"runner": "test"})
    assert [item.model_dump(mode="json") for item in first] == [
        item.model_dump(mode="json") for item in second
    ]


def test_markdown_annotations_insert_from_right_to_left() -> None:
    def annotation(annotation_id: str, position: int) -> Annotation:
        return Annotation(
            annotation_id=annotation_id,
            document_id="DOC-1",
            anchor_object_id="OBJ-1",
            anchor_position=position,
            logic_block_id=annotation_id,
            formalization_version_id="FORM-1",
            status="not-reviewed",
            summary_template_key="summary",
            proposition_summary=annotation_id,
            details_ref=f"details/{annotation_id}.json",
        )

    rendered = MarkdownAnnotationRenderer().render(
        "abcdef",
        [annotation("ANN-6", 6), annotation("ANN-2", 2)],
    )
    assert rendered.startswith("ab\n\n<!-- physics-review logic_block=ANN-2")
    assert "cdef\n\n<!-- physics-review logic_block=ANN-6" in rendered


def test_sqlite_new_flow_survives_reopen_and_repeated_render(tmp_path: Path) -> None:
    runtime, aggregate = _import(tmp_path)
    source_index = runtime.repository.get_source_index(aggregate.document.id)
    source_object_id = next(
        item.object_id for item in source_index.source_objects if item.kind.value == "paragraph"
    )
    formula_id = source_index.formulas[0].id
    provider = StaticFormalizationProvider(
        lambda request: _candidate(request, source_object_id, formula_id)
    )
    CreateFormalizationCandidates(runtime.repository, provider).execute(
        aggregate.document.id, ir_version="logic-ir-v1"
    )
    cards = CreateReviewCards(runtime.repository).execute(aggregate.document.id)
    for card in cards:
        runtime.record_semantic_decision.execute(
            HumanSemanticDecision(
                decision_id=f"DEC-{card.logic_block_id}",
                document_id=aggregate.document.id,
                review_card_id=card.review_card_id,
                candidate_content_hash=card.candidate_content_hash,
                action=SemanticDecisionAction.accept,
                actor="test",
                decided_at=datetime.now(timezone.utc),
            )
        )
    confirmed = runtime.confirm_formalization.execute(aggregate.document.id)
    runtime.compile_proof_tasks.execute(aggregate.document.id)
    first = runtime.render_annotated_copy.execute(aggregate.document.id)
    reopened = create_runtime(tmp_path / "review.db")
    second = reopened.render_annotated_copy.execute(aggregate.document.id)
    assert confirmed.formalization_version_id == second["artifact"].formalization_version_id
    assert first["reviewed_markdown"] == second["reviewed_markdown"]
    assert first["manifest"] == second["manifest"]


def _build_math_ir_v2_rational_identity_task(tmp_path: Path):
    content = (
        "# Rational identity\n\nAssume $x \\ne 0$ and $\\frac{x^2 - 1}{x} = x - \\frac{1}{x}$.\n"
    ).encode("utf-8")
    runtime, aggregate = _import(tmp_path, content=content)
    source_index = runtime.repository.get_source_index(aggregate.document.id)
    source_object_id = next(
        item.object_id for item in source_index.source_objects if item.kind.value == "paragraph"
    )
    assert len(source_index.formulas) == 2
    domain_formula_id, identity_formula_id = [item.id for item in source_index.formulas]
    original_formula_hashes = [item.latex_sha256 for item in source_index.formulas]
    x = {"node": "var", "symbol_ref": "SYM-x"}
    zero = {"node": "int", "value": 0}
    one = {"node": "int", "value": 1}
    left = {
        "node": "div",
        "division_semantics": "partial",
        "numerator": {
            "node": "sub",
            "left": {"node": "pow_nat", "base": x, "exponent": 2},
            "right": one,
        },
        "denominator": x,
    }
    right = {
        "node": "sub",
        "left": x,
        "right": {
            "node": "div",
            "division_semantics": "partial",
            "numerator": one,
            "denominator": x,
        },
    }
    domain_ir = {"node": "ne", "left": x, "right": zero}
    goal_ir = {"node": "eq", "left": left, "right": right}
    block = LogicBlockCandidate(
        logic_block_id="LB-RATIONAL",
        kind=LogicBlockKind.linear,
        source_object_ids=[source_object_id],
        premise_formula_ids=[domain_formula_id],
        conclusion_formula_ids=[identity_formula_id],
        condition_ids=["COND-X-NONZERO"],
        formal_proposition_ids=["PROP-RATIONAL"],
    )
    candidate = FormalizationCandidateSet(
        candidate_set_id="CSET-RATIONAL-GOLDEN",
        document_id=aggregate.document.id,
        source_index_version=source_index.source_index_version,
        ir_version="math-ir-v2",
        prompt_version="formalization-v2",
        provider="fixed-test-provider",
        model="fixed-json",
        logic_blocks=[block],
        symbol_interpretations=[
            SymbolInterpretationCandidate(
                symbol_id="SYM-x",
                surface_name="x",
                source_object_ids=[source_object_id],
                meaning="real variable x",
                formal_name="x",
                sort="Real",
                domain="real",
                type_ir="Real",
                quantifier="forall",
                dimension_ir={},
                scope_logic_block_id=block.logic_block_id,
            )
        ],
        math_expressions=[
            MathExpressionCandidate(
                expression_id="EXPR-IDENTITY",
                source_formula_ids=[identity_formula_id],
                source_object_ids=[source_object_id],
                role="predicate",
                math_ir=goal_ir,
                symbol_refs=["SYM-x"],
            )
        ],
        conditions=[
            ConditionCandidate(
                condition_id="COND-X-NONZERO",
                kind=ConditionKind.mathematical,
                source_object_ids=[source_object_id],
                statement="x is nonzero",
                formal_expression="x != 0",
                formal_language="math-ir-v2",
                predicate_ir=domain_ir,
                scope_logic_block_id=block.logic_block_id,
                required_by_ids=["PROP-RATIONAL"],
                origin=ConditionOrigin.explicit_text,
            )
        ],
        formal_propositions=[
            FormalPropositionCandidate(
                proposition_id="PROP-RATIONAL",
                logic_block_id=block.logic_block_id,
                quantified_symbol_ids=["SYM-x"],
                assumption_refs=["COND-X-NONZERO"],
                premise_formula_ids=[domain_formula_id],
                conclusion_formula_ids=[identity_formula_id],
                relation_kind="equality",
                formal_ir={
                    "ir_version": "math-ir-v2",
                    "binders": [{"symbol_ref": "SYM-x", "quantifier": "forall"}],
                    "hypotheses": [{"node": "condition_ref", "condition_id": "COND-X-NONZERO"}],
                    "goal": {"node": "predicate_ref", "expression_ref": "EXPR-IDENTITY"},
                },
                source_object_ids=[source_object_id],
            )
        ],
    )
    provider = StaticFormalizationProvider(lambda request: candidate)
    returned, report = CreateFormalizationCandidates(runtime.repository, provider).execute(
        aggregate.document.id
    )
    assert report.valid
    assert returned.ir_version == "math-ir-v2"
    cards = CreateReviewCards(runtime.repository).execute(aggregate.document.id)
    decision = HumanSemanticDecision(
        decision_id="DEC-RATIONAL-GOLDEN",
        document_id=aggregate.document.id,
        review_card_id=cards[0].review_card_id,
        candidate_content_hash=cards[0].candidate_content_hash,
        action=SemanticDecisionAction.accept,
        actor="human-reviewer",
        decided_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    runtime.record_semantic_decision.execute(decision)
    confirmed = runtime.confirm_formalization.execute(aggregate.document.id)
    assert confirmed.formalization_version_id.startswith("FORM-")
    assert confirmed.canonical_sha256 == confirmed.formalization_version_id.removeprefix("FORM-")

    tasks = runtime.compile_proof_tasks.execute(aggregate.document.id)
    assert len(tasks) == 1
    task = tasks[0]
    assert "(x : Real)" in task.theorem_declaration
    assert "≠ 0" in task.theorem_declaration
    assert "field_simp" in task.generated_source
    assert (
        task.theorem_declaration_sha256
        == hashlib.sha256(task.theorem_declaration.encode("utf-8")).hexdigest()
    )
    assert (
        task.generated_source_sha256
        == hashlib.sha256(task.generated_source.encode("utf-8")).hexdigest()
    )
    assert hashlib.sha256(task.proof_strategy_source.encode("utf-8")).hexdigest()

    assert [
        item.latex_sha256
        for item in runtime.repository.get_source_index(aggregate.document.id).formulas
    ] == original_formula_hashes
    return task


def test_math_ir_v2_rational_identity_golden_source_is_deterministic(tmp_path: Path) -> None:
    task = _build_math_ir_v2_rational_identity_task(tmp_path)
    assert "field_simp [h_COND_X_NONZERO] <;> ring" in task.generated_source
    assert task.proof_strategy_ir == {
        "kind": "sequence",
        "tactics": [
            {
                "name": "field_simp",
                "hypothesis_refs": ["h_COND_X_NONZERO"],
                "on_remaining_goals": "ring",
            }
        ],
    }


def _real_lean_environment_blocked(message: str) -> None:
    full_message = "REAL_LEAN_ENVIRONMENT_BLOCKED: " + message
    if os.environ.get("REQUIRE_REAL_LEAN_INTEGRATION") == "1":
        pytest.fail(full_message)
    pytest.skip(full_message)


@pytest.mark.real_lean
def test_real_lean_integration_compiles_actual_rational_identity(tmp_path: Path) -> None:
    project_dir = Path("lean_review").resolve()
    try:
        version = subprocess.run(
            ["lake", "env", "lean", "--version"],
            cwd=project_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        _real_lean_environment_blocked(str(exc))
        return
    if version.returncode != 0:
        _real_lean_environment_blocked(
            f"lake env lean --version exited {version.returncode}: "
            + (version.stdout or "")
            + (version.stderr or "")
        )
        return
    assert "Lean (version 4.32.2," in version.stdout

    task = _build_math_ir_v2_rational_identity_task(tmp_path)
    evidence = LeanTaskRunner(
        project_dir=project_dir,
        audit_dir=tmp_path / "lean-audits",
        timeout_seconds=180,
    ).run(task)

    assert evidence.status == "proved"
    assert evidence.exit_code == 0
    assert evidence.runner == "lean-lake/2.1-real"
    assert evidence.generated_source_sha256 == task.generated_source_sha256
    assert "TOOLCHAIN_EVIDENCE" in evidence.stdout
    assert "Lean (version 4.32.2," in evidence.stdout
