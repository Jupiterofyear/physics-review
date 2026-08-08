from physics_review.contracts.formalization import (
    ConfirmedFormalization,
    HumanSemanticDecision,
    SemanticDecisionAction,
)
from physics_review.domain.candidate_validation import FormalizationCandidateValidator
from physics_review.domain.formalization_edits import apply_decision_to_card
from physics_review.domain.versioning import canonical_json, sha256_text


class ConfirmFormalization:
    def __init__(self, repository) -> None:
        self._repository = repository
        self._validator = FormalizationCandidateValidator()

    def execute(self, document_id: str) -> ConfirmedFormalization:
        candidate_set, report = self._repository.get_current_formalization_candidate_set(
            document_id
        )
        if not report.valid:
            raise ValueError("CONFIRM_CANDIDATE_INVALID")
        source_index = self._repository.get_source_index(document_id)
        cards = self._repository.get_review_cards(document_id)
        decisions = self._repository.get_semantic_decisions(document_id)
        by_card: dict[str, HumanSemanticDecision] = {}
        for decision in decisions:
            if decision.review_card_id in by_card and decision.supersedes_decision_id is None:
                continue
            by_card[decision.review_card_id] = decision
        blocks = list(candidate_set.logic_blocks)
        symbols = list(candidate_set.symbol_interpretations)
        expressions = list(candidate_set.math_expressions)
        conditions = list(candidate_set.conditions)
        propositions = list(candidate_set.formal_propositions)
        decision_ids: list[str] = []
        for card in cards:
            if card.candidate_set_id != candidate_set.candidate_set_id:
                continue
            decision = by_card.get(card.review_card_id)
            if decision is None or decision.candidate_content_hash != card.candidate_content_hash:
                raise ValueError(f"CONFIRM_REVIEW_REQUIRED: {card.logic_block_id}")
            if decision.action == SemanticDecisionAction.reject_for_retranslation:
                raise ValueError(f"CONFIRM_RETRANSLATION_REQUIRED: {card.logic_block_id}")
            block, card_symbols, card_expressions, card_conditions, card_propositions = (
                apply_decision_to_card(card, decision)
            )
            blocks = [
                block if item.logic_block_id == block.logic_block_id else item for item in blocks
            ]
            symbols = [
                item for item in symbols if item.scope_logic_block_id != block.logic_block_id
            ] + card_symbols
            block_formula_ids = set(block.premise_formula_ids) | set(block.conclusion_formula_ids)
            block_source_ids = set(block.source_object_ids)
            expressions = [
                item
                for item in expressions
                if not (
                    set(item.source_object_ids) & block_source_ids
                    or set(item.source_formula_ids) & block_formula_ids
                )
            ] + card_expressions
            conditions = [
                item
                for item in conditions
                if item.scope_logic_block_id != block.logic_block_id
                and block.logic_block_id not in item.required_by_ids
            ] + card_conditions
            propositions = [
                item for item in propositions if item.logic_block_id != block.logic_block_id
            ] + card_propositions
            decision_ids.append(decision.decision_id)
        if len(decision_ids) != len(candidate_set.logic_blocks):
            raise ValueError("CONFIRM_REVIEW_REQUIRED")
        confirmed_payload = {
            "document_id": document_id,
            "source_index_version": source_index.source_index_version,
            "ir_version": candidate_set.ir_version,
            "confirmed_logic_blocks": [item.model_dump(mode="json") for item in blocks],
            "confirmed_symbols": [item.model_dump(mode="json") for item in symbols],
            "confirmed_expressions": [item.model_dump(mode="json") for item in expressions],
            "confirmed_conditions": [item.model_dump(mode="json") for item in conditions],
            "confirmed_propositions": [item.model_dump(mode="json") for item in propositions],
        }
        canonical_sha256 = sha256_text(canonical_json(confirmed_payload))
        existing = None
        try:
            existing = self._repository.get_current_confirmed_formalization(document_id)
        except KeyError:
            pass
        if existing is not None and existing.canonical_sha256 == canonical_sha256:
            return existing
        confirmed = ConfirmedFormalization(
            formalization_version_id="FORM-" + canonical_sha256,
            document_id=document_id,
            source_index_version=source_index.source_index_version,
            ir_version=candidate_set.ir_version,
            confirmed_logic_blocks=blocks,
            confirmed_symbols=symbols,
            confirmed_expressions=expressions,
            confirmed_conditions=conditions,
            confirmed_propositions=propositions,
            decision_ids=decision_ids,
            canonical_sha256=canonical_sha256,
        )
        candidate_for_validation = candidate_set.model_copy(
            update={
                "logic_blocks": blocks,
                "symbol_interpretations": symbols,
                "math_expressions": expressions,
                "conditions": conditions,
                "formal_propositions": propositions,
            }
        )
        validation = self._validator.validate(candidate_for_validation, source_index)
        if not validation.valid:
            raise ValueError("CONFIRM_PATCH_INVALID")
        self._repository.save_confirmed_formalization(confirmed)
        return confirmed
