from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from physics_review.contracts.common import VersionedContractModel
from physics_review.contracts.formalization import MathExpressionCandidate

MathIRVersion = Literal["math-ir-v2"]
MathNodeKind = Literal["term", "predicate", "formula"]


class TypeIR(BaseModel):
    """Closed transport representation of the supported scalar/function types."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    type: Literal["Nat", "Int", "Rat", "Real", "Complex", "Function"]
    arguments: list["TypeIR"] | None = None
    result: TypeIR | None = None

    @model_validator(mode="after")
    def validate_shape(self) -> "TypeIR":
        if self.type == "Function":
            if not self.arguments:
                raise ValueError("function type requires arguments")
            if self.result is None:
                raise ValueError("function type requires a result")
        elif self.arguments is not None or self.result is not None:
            raise ValueError("scalar type cannot contain function fields")
        return self


class DimensionIR(BaseModel):
    """Named-base dimensions; an empty object means dimensionless."""

    model_config = ConfigDict(extra="allow", frozen=True)

    @model_validator(mode="before")
    @classmethod
    def validate_exponents(cls, value: Any) -> Any:
        if not isinstance(value, dict):
            raise ValueError("dimension must be an object")
        if set(value) == {"arguments", "result"}:
            arguments = value.get("arguments")
            if not isinstance(arguments, list) or not arguments:
                raise ValueError("function dimension arguments must be a non-empty array")

            def validate_base(item: Any, label: str) -> None:
                if not isinstance(item, dict):
                    raise ValueError(f"{label} must be a dimension object")
                for key, exponent in item.items():
                    if not isinstance(key, str) or not key:
                        raise ValueError("dimension key must be a non-empty string")
                    if isinstance(exponent, bool) or not isinstance(exponent, int):
                        raise ValueError("dimension exponents must be integers")

            for index, item in enumerate(arguments):
                validate_base(item, f"arguments[{index}]")
            validate_base(value.get("result"), "result")
            return value
        for key, exponent in value.items():
            if not isinstance(key, str) or not key:
                raise ValueError("dimension key must be a non-empty string")
            if isinstance(exponent, bool) or not isinstance(exponent, int):
                raise ValueError("dimension exponents must be integers")
        return value


class MathIRBinder(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    symbol_ref: str = Field(min_length=1)
    quantifier: Literal["forall", "fixed", "exists"]


class ProofTacticIR(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: Literal["aesop", "ring", "norm_num", "linarith", "field_simp"]
    hypothesis_refs: list[str] = Field(default_factory=list)
    on_remaining_goals: Literal["ring"] | None = None

    @model_validator(mode="after")
    def validate_remaining_goals_tactic(self) -> "ProofTacticIR":
        if self.on_remaining_goals is not None and self.name != "field_simp":
            raise ValueError("only field_simp may specify on_remaining_goals")
        return self


class MathIRDocument(VersionedContractModel):
    """Transport envelope for a standalone math-ir-v2 document."""

    ir_version: MathIRVersion
    payload: dict[str, Any]

    @model_validator(mode="after")
    def validate_payload_version(self) -> "MathIRDocument":
        payload_version = self.payload.get("ir_version")
        if payload_version != self.ir_version:
            raise ValueError("payload ir_version does not match envelope")
        return self


class WellDefinednessObligation(VersionedContractModel):
    obligation_id: str = Field(min_length=1)
    proposition_id: str = Field(min_length=1)
    kind: Literal["division-domain", "differentiability"]
    predicate_ir: dict[str, Any]
    predicate_text: str = Field(min_length=1)
    discharged_by_condition_id: str | None = None


class ProofStrategyIR(VersionedContractModel):
    kind: Literal["sequence"] = "sequence"
    tactics: list[ProofTacticIR] = Field(default_factory=list)


__all__ = [
    "DimensionIR",
    "MathIRBinder",
    "MathIRDocument",
    "MathExpressionCandidate",
    "MathIRVersion",
    "MathNodeKind",
    "ProofStrategyIR",
    "ProofTacticIR",
    "TypeIR",
    "WellDefinednessObligation",
]
