from physics_review.contracts.formalization import HumanSemanticDecision


class RecordSemanticDecision:
    def __init__(self, repository) -> None:
        self._repository = repository

    def execute(self, decision: HumanSemanticDecision) -> HumanSemanticDecision:
        cards = self._repository.get_review_cards(decision.document_id)
        card = next(
            (item for item in cards if item.review_card_id == decision.review_card_id), None
        )
        if card is None:
            raise KeyError(f"review card not found: {decision.review_card_id}")
        if card.candidate_content_hash != decision.candidate_content_hash:
            raise ValueError("SEMANTIC_CANDIDATE_CONTENT_HASH_MISMATCH")
        if decision.supersedes_decision_id is not None:
            decisions = self._repository.get_semantic_decisions(decision.document_id)
            superseded = next(
                (item for item in decisions if item.decision_id == decision.supersedes_decision_id),
                None,
            )
            if superseded is None:
                raise ValueError("SEMANTIC_SUPERSEDES_NOT_FOUND")
            if (
                superseded.review_card_id != decision.review_card_id
                or superseded.candidate_content_hash != decision.candidate_content_hash
            ):
                raise ValueError("SEMANTIC_SUPERSEDES_SCOPE_MISMATCH")
        self._repository.save_semantic_decision(decision)
        return decision
