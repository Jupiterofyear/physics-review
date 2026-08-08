import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, cast

from physics_review.adapters.annotation_html import HtmlAnnotationRenderer
from physics_review.adapters.annotation_markdown import MarkdownAnnotationRenderer
from physics_review.contracts.annotation import AnnotatedArtifact, Annotation
from physics_review.domain.proof_status import evidence_matches_task
from physics_review.domain.versioning import canonical_json, sha256_text


class RenderAnnotatedCopy:
    def __init__(self, repository, markdown_renderer=None, html_renderer=None) -> None:
        self._repository = repository
        self._markdown_renderer = markdown_renderer or MarkdownAnnotationRenderer()
        self._html_renderer = html_renderer or HtmlAnnotationRenderer()

    def execute(self, document_id: str, output_directory: str | Path | None = None) -> dict:
        source_index = self._repository.get_source_index(document_id)
        confirmed = self._repository.get_current_confirmed_formalization(document_id)
        tasks = self._repository.get_proof_tasks(document_id, confirmed.formalization_version_id)
        evidence = self._repository.get_proof_evidence(document_id)
        annotations = self._annotations(source_index, confirmed, tasks, evidence)
        source_text = source_index.source_snapshot.normalized_text
        reviewed_markdown = self._markdown_renderer.render(source_text, annotations)
        reviewed_html = self._html_renderer.render(source_text, annotations)
        formalization_json = json.dumps(
            confirmed.model_dump(mode="json"), ensure_ascii=False, indent=2, sort_keys=True
        )
        files_content: dict[str, bytes] = {
            "reviewed.md": reviewed_markdown.encode("utf-8"),
            "reviewed.html": reviewed_html.encode("utf-8"),
            "formalization.json": formalization_json.encode("utf-8"),
        }
        for task in tasks:
            task_name = self._safe_file_component(task.proof_task_id)
            files_content[f"proof-evidence/task-{task_name}.json"] = task.model_dump_json(
                indent=2
            ).encode("utf-8")
        for item in evidence:
            evidence_name = self._safe_file_component(item.proof_evidence_id)
            files_content[f"proof-evidence/{evidence_name}.json"] = item.model_dump_json(
                indent=2
            ).encode("utf-8")
        for annotation in annotations:
            files_content[annotation.details_ref] = json.dumps(
                annotation.model_dump(mode="json"), ensure_ascii=False, indent=2, sort_keys=True
            ).encode("utf-8")
        hashes = {
            name: hashlib.sha256(content).hexdigest()
            for name, content in sorted(files_content.items())
        }
        manifest = {
            "schema_version": "2.0",
            "document_id": document_id,
            "source_index_version": source_index.source_index_version,
            "formalization_version_id": confirmed.formalization_version_id,
            "files": hashes,
        }
        manifest_bytes = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True).encode(
            "utf-8"
        )
        files_content["manifest.json"] = manifest_bytes
        manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()
        if output_directory is not None:
            output = Path(output_directory)
            output.mkdir(parents=True, exist_ok=True)
            for name, content in files_content.items():
                path = output / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
        artifact_seed = canonical_json(
            {
                "document_id": document_id,
                "source_index_version": source_index.source_index_version,
                "formalization_version_id": confirmed.formalization_version_id,
                "files": hashes,
                "manifest_sha256": manifest_sha256,
            }
        )
        artifact = AnnotatedArtifact(
            artifact_id="ART-" + sha256_text(artifact_seed),
            document_id=document_id,
            source_index_version=source_index.source_index_version,
            formalization_version_id=confirmed.formalization_version_id,
            output_directory=str(output_directory) if output_directory is not None else None,
            reviewed_markdown_sha256=hashes["reviewed.md"],
            reviewed_html_sha256=hashes["reviewed.html"],
            manifest_sha256=manifest_sha256,
            annotation_ids=[item.annotation_id for item in annotations],
            files={**hashes, "manifest.json": manifest_sha256},
            generated_at=datetime.now(timezone.utc),
        )
        self._repository.save_annotated_artifact(artifact)
        return {
            "artifact": artifact,
            "annotations": annotations,
            "reviewed_markdown": reviewed_markdown,
            "reviewed_html": reviewed_html,
            "formalization_json": formalization_json,
            "manifest": manifest,
            "files": [name for name in sorted(files_content)],
        }

    @staticmethod
    def _safe_file_component(value: str) -> str:
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", value).strip(" .")
        if not safe or safe in {".", ".."}:
            safe = "item"
        if safe != value or len(safe) > 120:
            digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]
            safe = f"{safe[:107].rstrip(' .')}-{digest}"
        return safe

    @staticmethod
    def _annotations(source_index, confirmed, tasks, evidence) -> list[Annotation]:
        objects = {item.object_id: item for item in source_index.source_objects}
        annotations: list[Annotation] = []
        for block in confirmed.confirmed_logic_blocks:
            anchor = next(
                (objects[item] for item in block.source_object_ids if item in objects), None
            )
            if anchor is None:
                raise ValueError(f"ANNOTATION_ANCHOR_UNKNOWN: {block.logic_block_id}")
            block_base_proposition_ids = {
                proposition.proposition_id
                for proposition in confirmed.confirmed_propositions
                if proposition.logic_block_id == block.logic_block_id
            }
            block_tasks = [
                task
                for task in tasks
                if any(
                    task.proposition_id == proposition_id
                    or task.proposition_id.startswith(proposition_id + ":")
                    for proposition_id in block_base_proposition_ids
                )
            ]
            block_proposition_ids = set(block_base_proposition_ids)
            block_proposition_ids.update(task.proposition_id for task in block_tasks)
            block_evidence = [
                item
                for item in evidence
                if item.document_id == confirmed.document_id
                and (
                    item.proposition_id in block_proposition_ids
                    or any(item.proof_task_id == task.proof_task_id for task in block_tasks)
                )
            ]
            current = [
                item
                for item in block_evidence
                if item.status != "stale"
                and any(
                    evidence_matches_task(item, task, confirmed.formalization_version_id)
                    for task in block_tasks
                )
            ]
            if current:
                statuses = {item.status for item in current}
                status = next(
                    (
                        value
                        for value in ("failed", "timeout", "unsupported", "proved")
                        if value in statuses
                    ),
                    "not-reviewed",
                )
            elif block_evidence:
                status = "stale"
            else:
                status = "not-reviewed"
            proposition_ids = [
                item.proposition_id
                for item in confirmed.confirmed_propositions
                if item.logic_block_id == block.logic_block_id
            ]
            proposition = next(
                (
                    item
                    for item in confirmed.confirmed_propositions
                    if item.logic_block_id == block.logic_block_id
                ),
                None,
            )
            premise_refs = list(block.premise_formula_ids)
            condition_refs = list(block.condition_ids)
            if proposition is not None:
                premise_refs.extend(
                    item for item in proposition.premise_formula_ids if item not in premise_refs
                )
                condition_refs.extend(
                    item for item in proposition.assumption_refs if item not in condition_refs
                )
            annotations.append(
                Annotation(
                    annotation_id=f"ANN-{confirmed.formalization_version_id}-{block.logic_block_id}",
                    document_id=confirmed.document_id,
                    anchor_object_id=anchor.object_id,
                    anchor_position=anchor.span.end_offset,
                    logic_block_id=block.logic_block_id,
                    formalization_version_id=confirmed.formalization_version_id,
                    proof_evidence_ids=[item.proof_evidence_id for item in block_evidence],
                    status=cast(
                        Literal[
                            "proved", "failed", "timeout", "unsupported", "stale", "not-reviewed"
                        ],
                        status,
                    ),
                    summary_template_key="logic-block-summary-v2",
                    proposition_summary=", ".join(proposition_ids) or "未生成形式命题",
                    premise_refs=premise_refs,
                    condition_refs=condition_refs,
                    unresolved_questions=list(block.ambiguities),
                    details_ref=(
                        "details/"
                        + RenderAnnotatedCopy._safe_file_component(block.logic_block_id)
                        + ".json"
                    ),
                )
            )
        return sorted(annotations, key=lambda item: (item.anchor_position, item.annotation_id))
