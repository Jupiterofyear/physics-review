import json
import sys
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from physics_review.adapters.ai_openai import (
    OpenAICandidateProvider,
    OpenAICompatibleCandidateProvider,
    OpenAICompatibleFormalizationProvider,
)
from physics_review.adapters.math_numeric import NumericSamplingBackend
from physics_review.adapters.math_wolfram import WolframScriptMathBackend
from physics_review.adapters.persistence_sqlite import SqliteReviewRepository
from physics_review.adapters.units_pint import PintDimensionalBackend
from physics_review.contracts.common import SourceSpan
from physics_review.contracts.document import DocumentSnapshot, ImportedDocumentAggregate
from physics_review.contracts.formalization import FormalizationRequest
from physics_review.contracts.review import (
    BackendEvidence,
    BackendIdentity,
    BackendResult,
    CandidateRequest,
    SourceExcerpt,
)
from physics_review.contracts.verification import MathObligation, ObligationKind


def _span(document_id: str, start: int, end: int) -> SourceSpan:
    return SourceSpan(
        document_id=document_id,
        start_offset=start,
        end_offset=end,
        start_line=1,
        start_column=start + 1,
        end_line=1,
        end_column=end + 1,
    )


def test_numeric_sampling_only_disproves_or_remains_unknown() -> None:
    backend = NumericSamplingBackend(sample_values=(-2, -1, 1, 2))
    disproved = backend.verify(
        MathObligation(
            id="OB-NUM-1",
            kind=ObligationKind.equality,
            conclusion_expression="x**2 + 1",
            timeout_seconds=5,
        )
    )
    unknown = backend.verify(
        MathObligation(
            id="OB-NUM-2",
            kind=ObligationKind.equality,
            conclusion_expression="x**2 - x**2",
            timeout_seconds=5,
        )
    )

    assert disproved.result == BackendResult.disproved
    assert disproved.counterexample is not None
    assert unknown.result == BackendResult.unknown
    assert unknown.result != BackendResult.proved


def test_pint_backend_reports_missing_optional_dependency(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "pint", None)

    evidence = PintDimensionalBackend().verify_equality(
        "EQ-UNIT-1",
        "x = y",
        {"x": "meter", "y": "meter"},
    )

    assert evidence.status.value == "unknown"
    assert evidence.diagnostics[0].code == "DIM_PINT_UNAVAILABLE"


class _FakeCompletions:
    def __init__(self, content: str) -> None:
        self.content = content
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(
            id="resp-test-1",
            choices=[SimpleNamespace(message=SimpleNamespace(content=self.content))],
        )


def test_openai_provider_strictly_parses_and_marks_candidates() -> None:
    document_id = "DOC-AI"
    completion = _FakeCompletions(
        json.dumps(
            {
                "candidates": [
                    {
                        "id": "CAND-1",
                        "kind": "condition",
                        "source_spans": [_span(document_id, 0, 5).model_dump(mode="json")],
                        "referenced_object_ids": [],
                        "statement": "x must be nonzero",
                        "formal_options": ["Ne(x, 0)"],
                        "affected_object_ids": ["EQ-1"],
                        "confidence_note": "candidate only",
                    }
                ]
            }
        )
    )
    client = SimpleNamespace(chat=SimpleNamespace(completions=completion))
    request = CandidateRequest(
        document_id=document_id,
        excerpts=[SourceExcerpt(span=_span(document_id, 0, 10), text="x != 0")],
        prompt_version="prompt-v2",
    )

    candidates = OpenAICandidateProvider(client, model="gpt-test").propose(request)

    assert candidates[0].status == "candidate"
    assert candidates[0].provider_name == "openai"
    assert candidates[0].model_name == "gpt-test"
    assert candidates[0].prompt_version == "prompt-v2"
    assert candidates[0].raw_response_ref == "openai-response:resp-test-1"
    assert completion.kwargs["response_format"] == {"type": "json_object"}


def test_openai_provider_rejects_verified_status() -> None:
    content = json.dumps({"candidates": [{"status": "verified"}]})
    client = SimpleNamespace(chat=SimpleNamespace(completions=_FakeCompletions(content)))
    request = CandidateRequest(
        document_id="DOC-AI",
        excerpts=[SourceExcerpt(span=_span("DOC-AI", 0, 1), text="x")],
        prompt_version="prompt-v1",
    )

    with pytest.raises(ValueError, match="AI_CLAIMS_VERIFICATION"):
        OpenAICandidateProvider(client, model="gpt-test").propose(request)


def test_openai_compatible_provider_records_the_actual_service_name() -> None:
    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=_FakeCompletions(
                json.dumps(
                    {
                        "candidates": [
                            {
                                "id": "CAND-DEEPSEEK-1",
                                "kind": "condition",
                                "source_spans": [
                                    _span("DOC-DEEPSEEK", 0, 5).model_dump(mode="json")
                                ],
                                "referenced_object_ids": [],
                                "statement": "x must be nonzero",
                                "formal_options": ["Ne(x, 0)"],
                                "affected_object_ids": ["EQ-1"],
                                "confidence_note": "candidate only",
                            }
                        ]
                    }
                )
            )
        )
    )
    request = CandidateRequest(
        document_id="DOC-DEEPSEEK",
        excerpts=[SourceExcerpt(span=_span("DOC-DEEPSEEK", 0, 10), text="x != 0")],
        prompt_version="prompt-v1",
    )

    candidates = OpenAICompatibleCandidateProvider(
        client,
        provider_name="deepseek",
        model="deepseek-chat",
    ).propose(request)

    assert candidates[0].provider_name == "deepseek"
    assert candidates[0].model_name == "deepseek-chat"
    assert candidates[0].raw_response_ref == "deepseek-response:resp-test-1"


def _formalization_request() -> FormalizationRequest:
    return FormalizationRequest(
        document_id="DOC-FORMAL-AI",
        source_index_version="INDEX-1",
        source_name="identity.md",
        normalized_text="x is nonzero",
        source_objects=[{"object_id": "OBJ-1"}],
        formula_registry=[{"formula_id": "FORM-1"}],
        prompt_version="formalization-v2",
    )


def _math_ir_v2_response() -> str:
    return json.dumps(
        {
            "candidate_set_id": "CSET-FORMAL-AI",
            "ir_version": "math-ir-v2",
            "logic_blocks": [],
            "symbol_interpretations": [],
            "math_expressions": [],
            "conditions": [],
            "formal_propositions": [],
            "diagnostics": [],
        }
    )


def test_formalization_provider_requires_explicit_math_ir_version_and_schema() -> None:
    completion = _FakeCompletions(_math_ir_v2_response())
    provider = OpenAICompatibleFormalizationProvider(
        SimpleNamespace(chat=SimpleNamespace(completions=completion)),
        provider_name="deepseek",
        model="deepseek-test",
    )

    candidate = provider.propose(_formalization_request())

    assert candidate.ir_version == "math-ir-v2"
    assert "math-ir-v2" in completion.kwargs["messages"][0]["content"]
    assert "math_expressions" in completion.kwargs["messages"][1]["content"]

    missing_version = _FakeCompletions(
        json.dumps(
            {
                "candidate_set_id": "CSET-FORMAL-AI",
                "logic_blocks": [],
                "symbol_interpretations": [],
                "math_expressions": [],
                "conditions": [],
                "formal_propositions": [],
                "diagnostics": [],
            }
        )
    )
    with pytest.raises(ValueError, match=r"AI_IR_VERSION_REQUIRED path=\$\.ir_version"):
        OpenAICompatibleFormalizationProvider(
            SimpleNamespace(chat=SimpleNamespace(completions=missing_version)),
            provider_name="deepseek",
            model="deepseek-test",
        ).propose(_formalization_request())


def test_formalization_provider_rejects_unstructured_math_and_lean_fallback() -> None:
    payload = json.loads(_math_ir_v2_response())
    payload["formal_propositions"] = [
        {
            "proposition_id": "PROP-1",
            "logic_block_id": "LB-1",
            "relation_kind": "equality",
            "formal_ir": "import Mathlib\n theorem fake := by sorry",
            "source_object_ids": ["OBJ-1"],
        }
    ]
    completion = _FakeCompletions(json.dumps(payload))
    with pytest.raises(
        ValueError,
        match=r"AI_MATH_IR_STRUCTURED_REQUIRED path=\$\.formal_propositions\[0\]\.formal_ir",
    ):
        OpenAICompatibleFormalizationProvider(
            SimpleNamespace(chat=SimpleNamespace(completions=completion)),
            provider_name="deepseek",
            model="deepseek-test",
        ).propose(_formalization_request())


def test_wolfram_backend_records_version_input_output_and_result() -> None:
    def runner(args: list[str], timeout: float):
        if args[-1] == "$Version":
            return SimpleNamespace(returncode=0, stdout="13.3.1\n", stderr="")
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps({"result": "disproved", "value": "False"}),
            stderr="",
        )

    evidence = WolframScriptMathBackend(command_runner=runner).verify(
        MathObligation(
            id="OB-W-1",
            kind=ObligationKind.equality,
            conclusion_expression="x + 1",
            timeout_seconds=5,
        )
    )

    assert evidence.backend.version == "13.3.1"
    assert evidence.result == BackendResult.disproved
    assert evidence.raw_output == '{"result": "disproved", "value": "False"}'
    assert evidence.raw_output_ref is not None
    assert "conclusion=['x + 1']" not in evidence.normalized_input
    assert "conclusion=x + 1" in evidence.normalized_input


def test_sqlite_evidence_uses_document_ownership(tmp_path) -> None:
    repository = SqliteReviewRepository(tmp_path / "review.db")
    for document_id in ("DOC-1", "DOC-2"):
        repository.save_import(
            ImportedDocumentAggregate(
                document=DocumentSnapshot(
                    id=document_id,
                    source_name=f"{document_id}.md",
                    encoding="utf-8",
                    byte_sha256="a" * 64,
                    text_sha256="b" * 64,
                    imported_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
                )
            )
        )
        repository.append_evidence(
            BackendEvidence(
                id=f"EVID-{document_id}",
                obligation_id=f"OB-{document_id}",
                document_id=document_id,
                backend=BackendIdentity(name="test", version="1", adapter_version="1"),
                result=BackendResult.unknown,
                normalized_input="x",
                duration_ms=1,
                created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            )
        )

    assert [item.id for item in repository.get_snapshot("DOC-1").evidence] == ["EVID-DOC-1"]
    assert [item.id for item in repository.get_snapshot("DOC-2").evidence] == ["EVID-DOC-2"]
