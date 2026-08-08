from physics_review.contracts.formalization import (
    CandidateValidationReport,
    FormalizationCandidateSet,
    ReadonlyFormulaRef,
    ReadonlySourceExcerpt,
    ReviewCard,
)
from physics_review.contracts.source import SourceIndex
from physics_review.domain.versioning import content_hash


class CreateReviewCards:
    def __init__(self, repository) -> None:
        self._repository = repository

    def execute(self, document_id: str) -> list[ReviewCard]:
        candidate_set, report = self._repository.get_current_formalization_candidate_set(
            document_id
        )
        if not report.valid:
            raise ValueError("REVIEW_QUEUE_CANDIDATE_INVALID")
        source_index = self._repository.get_source_index(document_id)
        cards = self.build(candidate_set, report, source_index)
        self._repository.save_review_cards(document_id, cards)
        return cards

    @staticmethod
    def build(
        candidate_set: FormalizationCandidateSet,
        report: CandidateValidationReport,
        source_index: SourceIndex,
    ) -> list[ReviewCard]:
        object_by_id = {item.object_id: item for item in source_index.source_objects}
        formula_by_id = {item.id: item for item in source_index.formulas}
        propositions_by_block: dict[str, list] = {}
        for proposition in candidate_set.formal_propositions:
            propositions_by_block.setdefault(proposition.logic_block_id, []).append(proposition)
        cards: list[ReviewCard] = []
        for block in candidate_set.logic_blocks:
            source_ids = list(block.source_object_ids)
            source_ids.extend(
                proposition.source_object_ids
                for proposition in propositions_by_block.get(block.logic_block_id, [])
            )
            flat_source_ids = []
            for item in source_ids:
                if isinstance(item, list):
                    flat_source_ids.extend(item)
                else:
                    flat_source_ids.append(item)
            excerpts: list[ReadonlySourceExcerpt] = []
            seen_objects: set[str] = set()
            for object_id in sorted(
                flat_source_ids,
                key=lambda value: (object_by_id[value].span.start_offset, value)
                if value in object_by_id
                else (10**18, value),
            ):
                if object_id in seen_objects or object_id not in object_by_id:
                    continue
                seen_objects.add(object_id)
                source_object = object_by_id[object_id]
                excerpts.append(
                    ReadonlySourceExcerpt(
                        object_id=source_object.object_id,
                        kind=source_object.kind.value,
                        text=source_object.raw_text,
                        start_offset=source_object.span.start_offset,
                        end_offset=source_object.span.end_offset,
                        sha256=source_object.raw_sha256,
                    )
                )
            formula_ids = list(block.premise_formula_ids) + list(block.conclusion_formula_ids)
            for proposition in propositions_by_block.get(block.logic_block_id, []):
                formula_ids.extend(proposition.premise_formula_ids)
                formula_ids.extend(proposition.conclusion_formula_ids)
            formula_refs: list[ReadonlyFormulaRef] = []
            for formula_id in sorted(
                set(formula_ids), key=lambda value: (formula_by_id[value].sequence, value)
            ):
                if formula_id not in formula_by_id:
                    continue
                formula = formula_by_id[formula_id]
                formula_refs.append(
                    ReadonlyFormulaRef(
                        formula_id=formula.id,
                        latex_raw=formula.latex_raw,
                        latex_sha256=formula.latex_sha256,
                        start_offset=formula.span.start_offset,
                        end_offset=formula.span.end_offset,
                    )
                )
            symbols = [
                item
                for item in candidate_set.symbol_interpretations
                if item.scope_logic_block_id == block.logic_block_id
            ]
            block_formula_ids = set(formula_ids)
            block_source_ids = set(flat_source_ids)
            expressions = [
                item
                for item in candidate_set.math_expressions
                if set(item.source_formula_ids) & block_formula_ids
                or set(item.source_object_ids) & block_source_ids
            ]
            conditions = [
                item
                for item in candidate_set.conditions
                if item.scope_logic_block_id == block.logic_block_id
                or block.logic_block_id in item.required_by_ids
            ]
            propositions = propositions_by_block.get(block.logic_block_id, [])
            card_content = {
                "logic": block.model_dump(mode="json"),
                "symbols": [item.model_dump(mode="json") for item in symbols],
                "expressions": [item.model_dump(mode="json") for item in expressions],
                "conditions": [item.model_dump(mode="json") for item in conditions],
                "propositions": [item.model_dump(mode="json") for item in propositions],
            }
            cards.append(
                ReviewCard(
                    document_id=candidate_set.document_id,
                    review_card_id=f"CARD-{candidate_set.candidate_set_id}-{block.logic_block_id}",
                    candidate_set_id=candidate_set.candidate_set_id,
                    logic_block_id=block.logic_block_id,
                    candidate_content_hash=content_hash(card_content, prefix="CARD-")[5:],
                    readonly_source_excerpts=excerpts,
                    readonly_formula_refs=formula_refs,
                    ai_logic_interpretation=block,
                    ai_symbol_interpretations=symbols,
                    ai_math_expressions=expressions,
                    ai_conditions=conditions,
                    ai_formal_propositions=propositions,
                    mechanical_diagnostics=[
                        item
                        for item in report.errors + report.warnings
                        if block.logic_block_id in item.path
                    ],
                )
            )
        return cards
