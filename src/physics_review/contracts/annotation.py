from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from physics_review.contracts.common import VersionedContractModel, ensure_aware


class Annotation(VersionedContractModel):
    annotation_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    anchor_object_id: str = Field(min_length=1)
    anchor_position: int = Field(ge=0)
    logic_block_id: str = Field(min_length=1)
    formalization_version_id: str = Field(min_length=1)
    proof_evidence_ids: list[str] = Field(default_factory=list)
    status: Literal["proved", "failed", "timeout", "unsupported", "stale", "not-reviewed"]
    summary_template_key: str = Field(min_length=1)
    proposition_summary: str = Field(min_length=1)
    premise_refs: list[str] = Field(default_factory=list)
    condition_refs: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    details_ref: str = Field(min_length=1)


class AnnotatedArtifact(VersionedContractModel):
    artifact_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    source_index_version: str = Field(min_length=1)
    formalization_version_id: str = Field(min_length=1)
    output_directory: str | None = None
    reviewed_markdown_sha256: str = Field(min_length=64, max_length=64)
    reviewed_html_sha256: str = Field(min_length=64, max_length=64)
    manifest_sha256: str = Field(min_length=64, max_length=64)
    annotation_ids: list[str] = Field(default_factory=list)
    files: dict[str, str] = Field(default_factory=dict)
    generated_at: datetime

    _aware_generated_at = field_validator("generated_at")(ensure_aware)
