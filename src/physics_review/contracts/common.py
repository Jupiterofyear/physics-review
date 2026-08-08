from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1.0"] = "1.0"


class VersionedContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["2.0"] = "2.0"


class SourceSpan(ContractModel):
    document_id: str = Field(min_length=1)
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=0)
    start_line: int = Field(ge=1)
    start_column: int = Field(ge=1)
    end_line: int = Field(ge=1)
    end_column: int = Field(ge=1)

    @field_validator("end_offset")
    @classmethod
    def validate_offset_order(cls, value: int, info):
        start_offset = info.data.get("start_offset")
        if start_offset is not None and value < start_offset:
            raise ValueError("end_offset must not be less than start_offset")
        return value

    @model_validator(mode="after")
    def validate_position_order(self):
        if (self.end_line, self.end_column) < (self.start_line, self.start_column):
            raise ValueError("end position must not precede start position")
        return self


class ReviewStatus(StrEnum):
    candidate = "candidate"
    verified = "verified"
    refuted = "refuted"
    unverified = "unverified"
    incomplete = "incomplete"
    ambiguous = "ambiguous"
    unsupported = "unsupported"
    inapplicable = "inapplicable"
    superseded = "superseded"
    backend_conflict = "backend-conflict"


class ReviewState(ContractModel):
    fidelity: ReviewStatus
    mathematical: ReviewStatus
    physical: ReviewStatus


class ModuleError(ContractModel):
    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    module: str = Field(min_length=1)
    retryable: bool
    object_refs: list[str] = Field(default_factory=list)
    details_ref: str | None = None


def ensure_aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime must include a timezone")
    return value
