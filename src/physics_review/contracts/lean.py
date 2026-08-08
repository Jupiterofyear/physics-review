from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from physics_review.contracts.common import ContractModel, ensure_aware


class LeanProofRequest(ContractModel):
    document_id: str = Field(min_length=1)
    proposition_id: str = Field(min_length=1)
    natural_language_statement: str = Field(min_length=1)
    natural_language_confirmed: bool
    lean_source: str = Field(min_length=1)
    source_refs: list[str] = Field(default_factory=list)
    allowed_axioms: list[str] = Field(default_factory=list)


class LeanVerificationResult(ContractModel):
    document_id: str
    proposition_id: str
    result: Literal["proved", "unknown", "error"]
    conclusion: Literal["gamma-entails-c", "rejected", "build-failed"]
    natural_language_confirmed: bool
    promotable_to_review: bool
    lean_version: str
    mathlib_version: str
    project_version: str
    input_file: str
    compile_log: str
    return_code: int
    created_at: datetime
    audit_file: str | None = None

    _aware_created_at = field_validator("created_at")(ensure_aware)
