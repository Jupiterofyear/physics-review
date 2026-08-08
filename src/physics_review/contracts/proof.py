from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator

from physics_review.contracts.common import VersionedContractModel, ensure_aware


class ProofTask(VersionedContractModel):
    proof_task_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    formalization_version_id: str = Field(min_length=1)
    proposition_id: str = Field(min_length=1)
    theorem_name: str = Field(min_length=1)
    theorem_statement: str = Field(min_length=1)
    generated_source: str = Field(min_length=1)
    generated_source_sha256: str = Field(min_length=64, max_length=64)
    theorem_declaration: str | None = None
    theorem_declaration_sha256: str | None = None
    proof_strategy_ir: dict[str, Any] | None = None
    proof_strategy_source: str | None = None
    proof_level: Literal["mathematical", "propositional-only", "unsupported"] = "propositional-only"
    dependency_proof_task_ids: list[str] = Field(default_factory=list)
    toolchain_spec: dict[str, Any] = Field(default_factory=dict)
    task_kind: str = Field(min_length=1)
    diagnostics: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_emission_metadata(self) -> "ProofTask":
        if (self.theorem_declaration is None) != (self.theorem_declaration_sha256 is None):
            raise ValueError("theorem declaration and hash must be provided together")
        if self.proof_strategy_source is not None and self.proof_strategy_ir is None:
            raise ValueError("proof strategy source requires proof_strategy_ir")
        return self


class ProofEvidenceStatus(StrEnum):
    proved = "proved"
    failed = "failed"
    timeout = "timeout"
    unsupported = "unsupported"
    stale = "stale"
    not_reviewed = "not-reviewed"


class ProofEvidence(VersionedContractModel):
    proof_evidence_id: str = Field(min_length=1)
    proof_task_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    formalization_version_id: str = Field(min_length=1)
    proposition_id: str = Field(min_length=1)
    generated_source_sha256: str = Field(min_length=64, max_length=64)
    runner: str = Field(min_length=1)
    lean_version: str = Field(min_length=1)
    mathlib_version: str = Field(min_length=1)
    project_version: str = Field(min_length=1)
    status: Literal["proved", "failed", "timeout", "unsupported", "stale", "not-reviewed"]
    exit_code: int
    stdout_ref: str | None = None
    stderr_ref: str | None = None
    stdout: str = ""
    stderr: str = ""
    duration_ms: int = Field(ge=0)
    created_at: datetime

    _aware_created_at = field_validator("created_at")(ensure_aware)
