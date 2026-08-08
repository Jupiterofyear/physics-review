from physics_review.contracts.common import ReviewState, ReviewStatus, SourceSpan
from physics_review.contracts.reasoning import Derivation, DerivationKind
from physics_review.domain.reasoning import ReasoningStructureRules


def derivation(kind: DerivationKind, *, branches=None, conclusion="C") -> Derivation:
    return Derivation(
        id="D-1",
        kind=kind,
        source_span=SourceSpan(
            document_id="DOC-1",
            start_offset=0,
            end_offset=1,
            start_line=1,
            start_column=1,
            end_line=1,
            end_column=2,
        ),
        premise_refs=["P"],
        condition_refs=["A"],
        conclusion_ref=conclusion,
        branch_refs=branches or [],
        evidence_ids=["E"],
        state=ReviewState(
            fidelity=ReviewStatus.unverified,
            mathematical=ReviewStatus.unverified,
            physical=ReviewStatus.unverified,
        ),
    )


def test_reasoning_rejects_missing_references() -> None:
    issues = ReasoningStructureRules().validate(
        derivation(DerivationKind.derivation), ["P", "A", "E"]
    )

    assert issues[0].code == "REASONING_UNKNOWN_REFERENCE"
    assert any(issue.object_refs[-1] == "C" for issue in issues)


def test_cases_generate_coverage_and_pairwise_exclusivity_obligations() -> None:
    item = derivation(DerivationKind.cases, branches=["B1", "B2", "B3"])

    obligations = ReasoningStructureRules().branch_obligations(
        item,
        {"B1": "x < 0", "B2": "x = 0", "B3": "x > 0"},
    )

    assert obligations[0].kind.value == "branch-coverage"
    assert [item.kind.value for item in obligations[1:]] == [
        "branch-exclusivity",
        "branch-exclusivity",
        "branch-exclusivity",
    ]


def test_parallel_models_do_not_generate_coverage_obligation() -> None:
    item = derivation(DerivationKind.parallel_models, branches=["M1", "M2"])

    assert ReasoningStructureRules().branch_obligations(item, {"M1": "M1", "M2": "M2"}) == []


def test_cases_generate_branch_conclusions_with_the_matching_condition() -> None:
    item = derivation(DerivationKind.cases, branches=["B1", "B2"])

    obligations = ReasoningStructureRules().branch_obligations(
        item,
        {"B1": "x < 0", "B2": "x >= 0"},
        branch_conclusions={"B1": "C1", "B2": "C2"},
    )

    conclusions = [item for item in obligations if item.kind.value == "implication"]
    assert [item.premise_expressions[-1] for item in conclusions] == ["x < 0", "x >= 0"]
    assert [item.conclusion_expression for item in conclusions] == ["C1", "C2"]
