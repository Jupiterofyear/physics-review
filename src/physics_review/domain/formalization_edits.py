from copy import deepcopy

from physics_review.contracts.formalization import (
    ConditionCandidate,
    FormalPropositionCandidate,
    HumanSemanticDecision,
    LogicBlockCandidate,
    MathExpressionCandidate,
    ReviewCard,
    SymbolInterpretationCandidate,
)

_ALLOWED_PATCH_FIELDS = {
    "logic_block",
    "ai_logic_interpretation",
    "kind",
    "source_object_ids",
    "premise_formula_ids",
    "conclusion_formula_ids",
    "condition_ids",
    "child_logic_block_ids",
    "referenced_logic_block_ids",
    "formal_proposition_ids",
    "mutually_exclusive",
    "confidence",
    "ambiguities",
    "symbols",
    "ai_symbol_interpretations",
    "conditions",
    "ai_conditions",
    "propositions",
    "ai_formal_propositions",
    "expressions",
    "ai_math_expressions",
}


def apply_decision_to_card(
    card: ReviewCard,
    decision: HumanSemanticDecision,
) -> tuple[
    LogicBlockCandidate,
    list[SymbolInterpretationCandidate],
    list[MathExpressionCandidate],
    list[ConditionCandidate],
    list[FormalPropositionCandidate],
]:
    block = card.ai_logic_interpretation
    symbols = list(card.ai_symbol_interpretations)
    expressions = list(card.ai_math_expressions)
    conditions = list(card.ai_conditions)
    propositions = list(card.ai_formal_propositions)
    if decision.action.value == "reject-for-retranslation":
        raise ValueError("FORMALIZATION_RETRANSLATION_REQUIRED")
    patch = deepcopy(decision.patch)
    unknown = set(patch) - _ALLOWED_PATCH_FIELDS
    if unknown:
        raise ValueError("SEMANTIC_PATCH_UNKNOWN_FIELD: " + ", ".join(sorted(unknown)))
    block_patch = patch.get("logic_block", patch.get("ai_logic_interpretation"))
    if isinstance(block_patch, dict):
        patched_block = LogicBlockCandidate.model_validate(
            {**block.model_dump(mode="json"), **block_patch}
        )
        if patched_block.logic_block_id != block.logic_block_id:
            raise ValueError("SEMANTIC_PATCH_LOGIC_BLOCK_ID_IMMUTABLE")
        block = patched_block
    direct_block_patch = {
        key: patch[key]
        for key in _ALLOWED_PATCH_FIELDS
        if key in patch
        and key
        not in {
            "logic_block",
            "ai_logic_interpretation",
            "symbols",
            "ai_symbol_interpretations",
            "expressions",
            "ai_math_expressions",
            "conditions",
            "ai_conditions",
            "propositions",
            "ai_formal_propositions",
        }
    }
    if direct_block_patch:
        block = LogicBlockCandidate.model_validate(
            {**block.model_dump(mode="json"), **direct_block_patch}
        )
    if "symbols" in patch or "ai_symbol_interpretations" in patch:
        raw_symbols = patch.get("symbols", patch.get("ai_symbol_interpretations"))
        if not isinstance(raw_symbols, list):
            raise ValueError("SEMANTIC_PATCH_SYMBOLS_INVALID")
        symbols = [SymbolInterpretationCandidate.model_validate(item) for item in raw_symbols]
    if "expressions" in patch or "ai_math_expressions" in patch:
        raw_expressions = patch.get("expressions", patch.get("ai_math_expressions"))
        if not isinstance(raw_expressions, list):
            raise ValueError("SEMANTIC_PATCH_EXPRESSIONS_INVALID")
        expressions = [MathExpressionCandidate.model_validate(item) for item in raw_expressions]
    if "conditions" in patch or "ai_conditions" in patch:
        raw_conditions = patch.get("conditions", patch.get("ai_conditions"))
        if not isinstance(raw_conditions, list):
            raise ValueError("SEMANTIC_PATCH_CONDITIONS_INVALID")
        conditions = [ConditionCandidate.model_validate(item) for item in raw_conditions]
    if "propositions" in patch or "ai_formal_propositions" in patch:
        raw_propositions = patch.get("propositions", patch.get("ai_formal_propositions"))
        if not isinstance(raw_propositions, list):
            raise ValueError("SEMANTIC_PATCH_PROPOSITIONS_INVALID")
        propositions = [
            FormalPropositionCandidate.model_validate(item) for item in raw_propositions
        ]
    return block, symbols, expressions, conditions, propositions
