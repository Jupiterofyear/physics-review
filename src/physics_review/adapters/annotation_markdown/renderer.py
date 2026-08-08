from physics_review.contracts.annotation import Annotation


class MarkdownAnnotationRenderer:
    def render(self, source_text: str, annotations: list[Annotation]) -> str:
        inserts: list[tuple[int, str, str]] = []
        for annotation in annotations:
            payload = self._comment(annotation)
            inserts.append((annotation.anchor_position, annotation.annotation_id, payload))
        result = source_text
        for position, _, payload in sorted(
            inserts, key=lambda item: (item[0], item[1]), reverse=True
        ):
            result = result[:position] + payload + result[position:]
        return result

    @staticmethod
    def _comment(annotation: Annotation) -> str:
        return (
            "\n\n<!-- physics-review "
            f"logic_block={annotation.logic_block_id} "
            f"formalization_version={annotation.formalization_version_id} "
            f"summary={annotation.proposition_summary} "
            f"premises={','.join(annotation.premise_refs) or '-'} "
            f"conditions={','.join(annotation.condition_refs) or '-'} "
            f"status={annotation.status} "
            f"evidence={','.join(annotation.proof_evidence_ids) or '-'} "
            f"unresolved={','.join(annotation.unresolved_questions) or '-'} "
            f"details={annotation.details_ref} -->\n"
        )


AnnotationMarkdownRenderer = MarkdownAnnotationRenderer
