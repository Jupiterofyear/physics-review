from __future__ import annotations

import re
from contextlib import contextmanager
from dataclasses import dataclass
from fractions import Fraction
from math import gcd
from typing import Any, Iterable, Iterator, TypeGuard

from physics_review.contracts.formalization import (
    ConditionCandidate,
    FormalPropositionCandidate,
    MathExpressionCandidate,
    SymbolInterpretationCandidate,
)
from physics_review.domain.versioning import canonical_json


class MathIRValidationError(ValueError):
    def __init__(self, code: str, message: str, path: str = "$") -> None:
        self.code = code
        self.path = path
        super().__init__(f"{code} at {path}: {message}")


@dataclass(frozen=True)
class TypeInfo:
    name: str
    arguments: tuple[TypeInfo, ...] = ()
    result: TypeInfo | None = None

    @classmethod
    def from_value(cls, value: Any, *, path: str = "$") -> TypeInfo:
        if isinstance(value, str):
            if value in {"Nat", "Int", "Rat", "Real", "Complex"}:
                return cls(value)
            raise MathIRValidationError("MATH_IR_UNSUPPORTED_TYPE", value, path)
        if not isinstance(value, dict) or set(value) - {"type", "arguments", "result"}:
            raise MathIRValidationError(
                "MATH_IR_INVALID_TYPE", "type must be a closed object", path
            )
        name = value.get("type")
        if name in {"Nat", "Int", "Rat", "Real", "Complex"}:
            if set(value) != {"type"}:
                raise MathIRValidationError(
                    "MATH_IR_UNKNOWN_FIELD", "scalar type has extra fields", path
                )
            return cls(str(name))
        if name != "Function":
            raise MathIRValidationError("MATH_IR_UNSUPPORTED_TYPE", str(name), path)
        arguments = value.get("arguments")
        if not isinstance(arguments, list) or not arguments:
            raise MathIRValidationError(
                "MATH_IR_INVALID_TYPE", "function arguments are required", path
            )
        if "result" not in value:
            raise MathIRValidationError("MATH_IR_INVALID_TYPE", "function result is required", path)
        return cls(
            "Function",
            tuple(
                cls.from_value(item, path=f"{path}.arguments[{index}]")
                for index, item in enumerate(arguments)
            ),
            cls.from_value(value["result"], path=f"{path}.result"),
        )

    @property
    def is_numeric(self) -> bool:
        return self.name in {"Nat", "Int", "Rat", "Real", "Complex"}

    @property
    def is_ordered(self) -> bool:
        return self.name in {"Nat", "Int", "Rat", "Real"}

    def equal(self, other: TypeInfo) -> bool:
        return self == other

    def lean(self) -> str:
        if self.name != "Function":
            return self.name
        assert self.result is not None
        args = " -> ".join(item.lean() for item in self.arguments)
        return f"({args} -> {self.result.lean()})"


DimensionBase = dict[str, int]
Dimension = DimensionBase | dict[str, Any] | None


def normalize_dimension(value: Any, *, path: str = "$") -> Dimension:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise MathIRValidationError(
            "MATH_IR_INVALID_DIMENSION", "dimension must be an object", path
        )
    if set(value) == {"arguments", "result"}:
        arguments = value.get("arguments")
        if not isinstance(arguments, list) or not arguments:
            raise MathIRValidationError(
                "MATH_IR_INVALID_DIMENSION", "function dimension arguments are required", path
            )
        normalized_arguments = [
            normalize_dimension(item, path=f"{path}.arguments[{index}]")
            for index, item in enumerate(arguments)
        ]
        if any(item is None or not _is_base_dimension(item) for item in normalized_arguments):
            raise MathIRValidationError(
                "MATH_IR_INVALID_DIMENSION",
                "function argument dimensions must be known base dimensions",
                path,
            )
        result_dimension = normalize_dimension(value.get("result"), path=f"{path}.result")
        if result_dimension is None or not _is_base_dimension(result_dimension):
            raise MathIRValidationError(
                "MATH_IR_INVALID_DIMENSION",
                "function result dimension must be a known base dimension",
                path,
            )
        return {"arguments": normalized_arguments, "result": result_dimension}
    result: dict[str, int] = {}
    for key, exponent in value.items():
        if not isinstance(key, str) or not key:
            raise MathIRValidationError(
                "MATH_IR_INVALID_DIMENSION", "dimension key is invalid", path
            )
        if isinstance(exponent, bool) or not isinstance(exponent, int):
            raise MathIRValidationError(
                "MATH_IR_INVALID_DIMENSION", "dimension exponent is not an integer", path
            )
        if exponent:
            result[key] = exponent
    return dict(sorted(result.items()))


def _is_base_dimension(value: Any) -> TypeGuard[DimensionBase]:
    return isinstance(value, dict) and all(
        isinstance(key, str) and isinstance(exponent, int) for key, exponent in value.items()
    )


def _function_dimension(
    value: Dimension, *, path: str
) -> tuple[list[DimensionBase], DimensionBase]:
    if not isinstance(value, dict) or set(value) != {"arguments", "result"}:
        raise MathIRValidationError(
            "MATH_IR_DIMENSION_UNKNOWN",
            "function dimension is required for function application",
            path,
        )
    arguments = value["arguments"]
    result = value["result"]
    if not isinstance(arguments, list) or not all(_is_base_dimension(item) for item in arguments):
        raise MathIRValidationError(
            "MATH_IR_DIMENSION_UNKNOWN", "function argument dimension is unknown", path
        )
    if not _is_base_dimension(result):
        raise MathIRValidationError(
            "MATH_IR_DIMENSION_UNKNOWN", "function result dimension is unknown", path
        )
    return [item for item in arguments if _is_base_dimension(item)], result


def add_dimensions(left: Dimension, right: Dimension, *, path: str) -> Dimension:
    if (
        left is None
        or right is None
        or not _is_base_dimension(left)
        or not _is_base_dimension(right)
    ):
        raise MathIRValidationError("MATH_IR_DIMENSION_UNKNOWN", "dimension is unknown", path)
    result = dict(left)
    for key, value in right.items():
        result[key] = result.get(key, 0) + value
        if result[key] == 0:
            del result[key]
    return dict(sorted(result.items()))


def subtract_dimensions(left: Dimension, right: Dimension, *, path: str) -> Dimension:
    if (
        left is None
        or right is None
        or not _is_base_dimension(left)
        or not _is_base_dimension(right)
    ):
        raise MathIRValidationError("MATH_IR_DIMENSION_UNKNOWN", "dimension is unknown", path)
    return add_dimensions(left, {key: -value for key, value in right.items()}, path=path)


def scale_dimension(value: Dimension, exponent: int, *, path: str) -> Dimension:
    if value is None or not _is_base_dimension(value):
        raise MathIRValidationError("MATH_IR_DIMENSION_UNKNOWN", "dimension is unknown", path)
    return normalize_dimension({key: exponent * item for key, item in value.items()}, path=path)


@dataclass(frozen=True)
class Obligation:
    kind: str
    predicate_ir: dict[str, Any]
    predicate_text: str
    path: str


@dataclass(frozen=True)
class ExpressionResult:
    text: str
    type_info: TypeInfo
    dimension: Dimension
    obligations: tuple[Obligation, ...] = ()


@dataclass(frozen=True)
class FormulaResult:
    text: str
    obligations: tuple[Obligation, ...] = ()


@dataclass(frozen=True)
class CompiledBranchCase:
    branch_id: str
    condition: str
    conclusion: str | None = None


@dataclass(frozen=True)
class CompiledProposition:
    proposition_id: str
    binders: tuple[tuple[str, str, str], ...]
    hypotheses: tuple[tuple[str, str], ...]
    goal: str
    obligations: tuple[Obligation, ...]
    unresolved_obligations: tuple[Obligation, ...] = ()
    branch_goals: tuple[str, ...] = ()
    branch_cases: tuple[CompiledBranchCase, ...] = ()

    @property
    def branch_conditions(self) -> tuple[str, ...]:
        return self.branch_goals


_TERM_FIELDS: dict[str, set[str]] = {
    "var": {"node", "symbol_ref"},
    "int": {"node", "value"},
    "rat": {"node", "numerator", "denominator"},
    "cast": {"node", "operand", "target_type"},
    "neg": {"node", "operand"},
    "add": {"node", "operands"},
    "sub": {"node", "left", "right"},
    "mul": {"node", "operands"},
    "div": {"node", "numerator", "denominator", "division_semantics"},
    "pow_nat": {"node", "base", "exponent"},
    "abs": {"node", "operand"},
    "app": {"node", "function", "arguments"},
    "deriv": {"node", "function", "at"},
}
_PREDICATE_FIELDS: dict[str, set[str]] = {
    name: {"node", "left", "right"} for name in ("eq", "ne", "lt", "le", "gt", "ge")
}
_PREDICATE_FIELDS.update(
    {
        "differentiable_at": {"node", "function", "at"},
        "approx_abs": {"node", "left", "right", "tolerance", "scope"},
        "approx_rel": {"node", "left", "right", "tolerance", "scope"},
        "predicate_ref": {"node", "expression_ref"},
        "condition_ref": {"node", "condition_id"},
    }
)
_FORMULA_FIELDS: dict[str, set[str]] = {
    "not": {"node", "operand"},
    "and": {"node", "operands"},
    "or": {"node", "operands"},
    "implies": {"node", "premises", "conclusion"},
    "iff": {"node", "left", "right"},
    "forall": {"node", "binders", "body"},
    "exists": {"node", "binders", "body"},
    "false": {"node"},
}
_UNSUPPORTED_NODES = {
    "integral",
    "sum",
    "limit",
    "sqrt",
    "log",
    "sin",
    "cos",
    "exp",
    "matrix",
    "piecewise",
}


class MathIRNormalizer:
    """Strict structural validator and canonicalizer for math-ir-v2."""

    def normalize(self, value: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise MathIRValidationError("MATH_IR_NOT_OBJECT", "IR must be an object")
        if "ir_version" not in value:
            raise MathIRValidationError(
                "MATH_IR_VERSION_REQUIRED", "ir_version is required", "$.ir_version"
            )
        if value.get("ir_version") != "math-ir-v2":
            raise MathIRValidationError("MATH_IR_UNSUPPORTED_VERSION", "expected math-ir-v2")
        allowed = {"ir_version", "binders", "hypotheses", "goal"}
        self._check_fields(value, allowed, "$")
        if not isinstance(value.get("binders"), list):
            raise MathIRValidationError(
                "MATH_IR_BINDERS_REQUIRED", "binders must be an array", "$.binders"
            )
        if not isinstance(value.get("hypotheses"), list):
            raise MathIRValidationError(
                "MATH_IR_HYPOTHESES_REQUIRED", "hypotheses must be an array", "$.hypotheses"
            )
        if "goal" not in value:
            raise MathIRValidationError("MATH_IR_GOAL_REQUIRED", "goal is required", "$")
        binders = []
        seen_binders: set[str] = set()
        for index, binder in enumerate(value["binders"]):
            path = f"$.binders[{index}]"
            normalized_binder = self._normalize_binder(binder, path, top_level=True)
            if normalized_binder["symbol_ref"] in seen_binders:
                raise MathIRValidationError(
                    "MATH_IR_DUPLICATE_BINDER", normalized_binder["symbol_ref"], path
                )
            seen_binders.add(normalized_binder["symbol_ref"])
            binders.append(normalized_binder)
        normalized: dict[str, Any] = {
            "ir_version": "math-ir-v2",
            "binders": binders,
            "hypotheses": [
                self.normalize_formula(item, path=f"$.hypotheses[{index}]")
                for index, item in enumerate(value["hypotheses"])
            ],
            "goal": self.normalize_formula(value["goal"], path="$.goal"),
        }
        for index, item in enumerate(normalized["hypotheses"]):
            self._ensure_proposition_formula(item, f"$.hypotheses[{index}]")
        self._ensure_proposition_formula(normalized["goal"], "$.goal")
        return normalized

    def normalize_expression(self, value: dict[str, Any], *, path: str = "$") -> dict[str, Any]:
        if not isinstance(value, dict):
            raise MathIRValidationError("MATH_IR_NOT_OBJECT", "expression must be an object", path)
        node = value.get("node")
        if node not in _TERM_FIELDS:
            if node in _UNSUPPORTED_NODES:
                raise MathIRValidationError("MATH_IR_UNSUPPORTED_NODE", str(node), path)
            raise MathIRValidationError("MATH_IR_UNKNOWN_NODE", str(node), path)
        self._check_fields(value, _TERM_FIELDS[node], path)
        self._require_fields(value, _TERM_FIELDS[node] - {"node"}, path)
        if node == "var":
            self._require_ref(value, "symbol_ref", path)
        elif node == "int":
            self._require_integer(value, "value", path)
        elif node == "rat":
            numerator = self._require_integer(value, "numerator", path)
            denominator = self._require_integer(value, "denominator", path)
            if denominator <= 0:
                raise MathIRValidationError(
                    "MATH_IR_INVALID_RATIONAL", "denominator must be positive", path
                )
            divisor = gcd(abs(numerator), denominator)
            value = dict(value)
            value["numerator"] = numerator // divisor
            value["denominator"] = denominator // divisor
        elif node == "cast":
            self._require_fields(value, {"operand", "target_type"}, path)
            self._require_type(value["target_type"], f"{path}.target_type")
            value = dict(value)
            value["operand"] = self.normalize_expression(value["operand"], path=f"{path}.operand")
        elif node in {"neg", "abs"}:
            self._require_fields(value, {"operand"}, path)
            value = dict(value)
            value["operand"] = self.normalize_expression(value["operand"], path=f"{path}.operand")
        elif node in {"add", "mul"}:
            self._require_fields(value, {"operands"}, path)
            operands = value.get("operands")
            if not isinstance(operands, list) or len(operands) < 2:
                raise MathIRValidationError(
                    "MATH_IR_OPERANDS_REQUIRED", "at least two operands are required", path
                )
            value = dict(value)
            value["operands"] = [
                self.normalize_expression(item, path=f"{path}.operands[{index}]")
                for index, item in enumerate(operands)
            ]
        elif node in {"sub", "div"}:
            self._require_fields(
                value,
                {"left", "right"}
                if node == "sub"
                else {"numerator", "denominator", "division_semantics"},
                path,
            )
            value = dict(value)
            for key in ("left", "right") if node == "sub" else ("numerator", "denominator"):
                value[key] = self.normalize_expression(value[key], path=f"{path}.{key}")
            if node == "div" and value.get("division_semantics") != "partial":
                raise MathIRValidationError(
                    "MATH_IR_UNSUPPORTED_DIVISION", "only partial division is supported", path
                )
        elif node == "pow_nat":
            self._require_fields(value, {"base", "exponent"}, path)
            exponent = self._require_integer(value, "exponent", path)
            if exponent < 0:
                raise MathIRValidationError(
                    "MATH_IR_INVALID_POWER", "exponent must be non-negative", path
                )
            value = dict(value)
            value["base"] = self.normalize_expression(value["base"], path=f"{path}.base")
        elif node == "app":
            self._require_fields(value, {"function", "arguments"}, path)
            arguments = value.get("arguments")
            if not isinstance(arguments, list):
                raise MathIRValidationError(
                    "MATH_IR_ARGUMENTS_REQUIRED", "arguments must be an array", path
                )
            value = dict(value)
            value["function"] = self.normalize_expression(
                value["function"], path=f"{path}.function"
            )
            value["arguments"] = [
                self.normalize_expression(item, path=f"{path}.arguments[{index}]")
                for index, item in enumerate(arguments)
            ]
        elif node == "deriv":
            self._require_fields(value, {"function", "at"}, path)
            value = dict(value)
            value["function"] = self.normalize_expression(
                value["function"], path=f"{path}.function"
            )
            value["at"] = self.normalize_expression(value["at"], path=f"{path}.at")
        return self._ordered(value)

    def normalize_predicate(self, value: dict[str, Any], *, path: str = "$") -> dict[str, Any]:
        if not isinstance(value, dict):
            raise MathIRValidationError("MATH_IR_NOT_OBJECT", "predicate must be an object", path)
        node = value.get("node")
        if node not in _PREDICATE_FIELDS:
            if node in _UNSUPPORTED_NODES:
                raise MathIRValidationError("MATH_IR_UNSUPPORTED_NODE", str(node), path)
            raise MathIRValidationError("MATH_IR_UNKNOWN_NODE", str(node), path)
        self._check_fields(value, _PREDICATE_FIELDS[node], path)
        try:
            self._require_fields(value, _PREDICATE_FIELDS[node] - {"node"}, path)
        except MathIRValidationError as exc:
            if node in {"approx_abs", "approx_rel"} and "scope" in str(exc):
                raise MathIRValidationError(
                    "MATH_IR_UNSUPPORTED_APPROXIMATION_SCOPE",
                    "approximation scope must be declared as pointwise",
                    f"{path}.scope",
                ) from exc
            raise
        value = dict(value)
        if node in {"eq", "ne", "lt", "le", "gt", "ge"}:
            self._require_fields(value, {"left", "right"}, path)
            value["left"] = self.normalize_expression(value["left"], path=f"{path}.left")
            value["right"] = self.normalize_expression(value["right"], path=f"{path}.right")
        elif node == "differentiable_at":
            self._require_fields(value, {"function", "at"}, path)
            value["function"] = self.normalize_expression(
                value["function"], path=f"{path}.function"
            )
            value["at"] = self.normalize_expression(value["at"], path=f"{path}.at")
        elif node in {"approx_abs", "approx_rel"}:
            self._require_fields(value, {"left", "right", "tolerance", "scope"}, path)
            if value.get("scope") != "pointwise":
                raise MathIRValidationError(
                    "MATH_IR_UNSUPPORTED_APPROXIMATION_SCOPE",
                    "only pointwise approximation is supported",
                    f"{path}.scope",
                )
            for key in ("left", "right", "tolerance"):
                value[key] = self.normalize_expression(value[key], path=f"{path}.{key}")
        else:
            self._require_ref(
                value, "expression_ref" if node == "predicate_ref" else "condition_id", path
            )
        return self._ordered(value)

    def normalize_formula(self, value: dict[str, Any], *, path: str = "$") -> dict[str, Any]:
        if not isinstance(value, dict):
            raise MathIRValidationError("MATH_IR_NOT_OBJECT", "formula must be an object", path)
        node = value.get("node")
        if node in _PREDICATE_FIELDS:
            return self.normalize_predicate(value, path=path)
        if node not in _FORMULA_FIELDS:
            if node in _UNSUPPORTED_NODES:
                raise MathIRValidationError("MATH_IR_UNSUPPORTED_NODE", str(node), path)
            raise MathIRValidationError("MATH_IR_UNKNOWN_NODE", str(node), path)
        self._check_fields(value, _FORMULA_FIELDS[node], path)
        self._require_fields(value, _FORMULA_FIELDS[node] - {"node"}, path)
        value = dict(value)
        if node == "not":
            self._require_fields(value, {"operand"}, path)
            value["operand"] = self.normalize_formula(value["operand"], path=f"{path}.operand")
        elif node in {"and", "or"}:
            self._require_fields(value, {"operands"}, path)
            operands = value.get("operands")
            if not isinstance(operands, list) or len(operands) < 2:
                raise MathIRValidationError(
                    "MATH_IR_OPERANDS_REQUIRED", "at least two formulas are required", path
                )
            value["operands"] = [
                self.normalize_formula(item, path=f"{path}.operands[{index}]")
                for index, item in enumerate(operands)
            ]
        elif node == "implies":
            self._require_fields(value, {"premises", "conclusion"}, path)
            premises = value.get("premises")
            if not isinstance(premises, list) or not premises:
                raise MathIRValidationError(
                    "MATH_IR_PREMISES_REQUIRED", "at least one premise is required", path
                )
            value["premises"] = [
                self.normalize_formula(item, path=f"{path}.premises[{index}]")
                for index, item in enumerate(premises)
            ]
            value["conclusion"] = self.normalize_formula(
                value["conclusion"], path=f"{path}.conclusion"
            )
        elif node == "iff":
            self._require_fields(value, {"left", "right"}, path)
            value["left"] = self.normalize_formula(value["left"], path=f"{path}.left")
            value["right"] = self.normalize_formula(value["right"], path=f"{path}.right")
        elif node in {"forall", "exists"}:
            self._require_fields(value, {"binders", "body"}, path)
            binders = value.get("binders")
            if not isinstance(binders, list) or not binders:
                raise MathIRValidationError(
                    "MATH_IR_BINDERS_REQUIRED", "at least one binder is required", path
                )
            value["binders"] = [
                self._normalize_binder(
                    item, f"{path}.binders[{index}]", top_level=False, quantifier=node
                )
                for index, item in enumerate(binders)
            ]
            nested_refs = [item["symbol_ref"] for item in value["binders"]]
            if len(set(nested_refs)) != len(nested_refs):
                raise MathIRValidationError(
                    "MATH_IR_DUPLICATE_BINDER", "nested binder repeats a symbol", path
                )
            value["body"] = self.normalize_formula(value["body"], path=f"{path}.body")
        return self._ordered(value)

    @staticmethod
    def _ordered(value: dict[str, Any]) -> dict[str, Any]:
        return {key: value[key] for key in sorted(value)}

    @staticmethod
    def _check_fields(value: dict[str, Any], allowed: set[str], path: str) -> None:
        unknown = set(value) - allowed
        if unknown:
            raise MathIRValidationError("MATH_IR_UNKNOWN_FIELD", ", ".join(sorted(unknown)), path)

    @staticmethod
    def _require_fields(value: dict[str, Any], required: set[str], path: str) -> None:
        missing = required - set(value)
        if missing:
            raise MathIRValidationError("MATH_IR_REQUIRED_FIELD", ", ".join(sorted(missing)), path)

    @classmethod
    def _normalize_binder(
        cls,
        binder: Any,
        path: str,
        *,
        top_level: bool,
        quantifier: str | None = None,
    ) -> dict[str, str]:
        if not isinstance(binder, dict):
            raise MathIRValidationError("MATH_IR_INVALID_BINDER", "binder must be an object", path)
        cls._check_fields(binder, {"symbol_ref", "quantifier"}, path)
        cls._require_fields(binder, {"symbol_ref", "quantifier"}, path)
        symbol_ref = binder.get("symbol_ref")
        binder_quantifier = binder.get("quantifier")
        if not isinstance(symbol_ref, str) or not symbol_ref:
            raise MathIRValidationError("MATH_IR_UNKNOWN_REFERENCE", "symbol_ref is required", path)
        allowed = {"forall", "fixed"} if top_level else {"forall", "exists"}
        if binder_quantifier not in allowed:
            raise MathIRValidationError(
                "MATH_IR_UNSUPPORTED_QUANTIFIER",
                "unsupported binder quantifier",
                f"{path}.quantifier",
            )
        if quantifier is not None and binder_quantifier != quantifier:
            raise MathIRValidationError(
                "MATH_IR_UNSUPPORTED_QUANTIFIER",
                "nested binder quantifier must match its formula node",
                f"{path}.quantifier",
            )
        return {"symbol_ref": symbol_ref, "quantifier": binder_quantifier}

    @staticmethod
    def _require_ref(value: dict[str, Any], key: str, path: str) -> str:
        item = value.get(key)
        if not isinstance(item, str) or not item:
            raise MathIRValidationError("MATH_IR_UNKNOWN_REFERENCE", f"{key} is required", path)
        return item

    @classmethod
    def _ensure_proposition_formula(cls, value: dict[str, Any], path: str) -> None:
        node = value.get("node")
        if node in {"predicate_ref", "condition_ref"} or node == "false":
            return
        if node in {"not"}:
            cls._ensure_proposition_formula(value["operand"], f"{path}.operand")
            return
        if node in {"and", "or"}:
            for index, item in enumerate(value["operands"]):
                cls._ensure_proposition_formula(item, f"{path}.operands[{index}]")
            return
        if node == "implies":
            for index, item in enumerate(value["premises"]):
                cls._ensure_proposition_formula(item, f"{path}.premises[{index}]")
            cls._ensure_proposition_formula(value["conclusion"], f"{path}.conclusion")
            return
        if node == "iff":
            cls._ensure_proposition_formula(value["left"], f"{path}.left")
            cls._ensure_proposition_formula(value["right"], f"{path}.right")
            return
        if node in {"forall", "exists"}:
            cls._ensure_proposition_formula(value["body"], f"{path}.body")
            return
        if node in _PREDICATE_FIELDS:
            raise MathIRValidationError(
                "MATH_IR_INLINE_PREDICATE_FORBIDDEN",
                "proposition formal_ir must reference a registered predicate",
                path,
            )
        raise MathIRValidationError("MATH_IR_UNKNOWN_NODE", str(node), path)

    @staticmethod
    def _require_integer(value: dict[str, Any], key: str, path: str) -> int:
        item = value.get(key)
        if isinstance(item, bool) or not isinstance(item, int):
            raise MathIRValidationError(
                "MATH_IR_INVALID_INTEGER", f"{key} must be an integer", path
            )
        return item

    @staticmethod
    def _require_type(value: Any, path: str) -> None:
        TypeInfo.from_value(value, path=path)


class MathIRCompiler:
    def __init__(self, normalizer: MathIRNormalizer | None = None) -> None:
        self.normalizer = normalizer or MathIRNormalizer()
        self.symbols: dict[str, tuple[TypeInfo, Dimension, str]] = {}
        self.expressions: dict[str, MathExpressionCandidate] = {}
        self.conditions: dict[str, ConditionCandidate] = {}
        self.bound_symbols: set[str] | None = None
        self._symbol_candidates: tuple[SymbolInterpretationCandidate, ...] = ()
        self._reference_stack: list[tuple[str, str]] = []

    def compile_proposition(
        self,
        proposition: FormalPropositionCandidate,
        symbols: Iterable[SymbolInterpretationCandidate],
        expressions: Iterable[MathExpressionCandidate] = (),
        conditions: Iterable[ConditionCandidate] = (),
        *,
        allow_unresolved: bool = False,
    ) -> CompiledProposition:
        symbol_items = list(symbols)
        expression_items = list(expressions)
        condition_items = list(conditions)
        if not isinstance(proposition.formal_ir, dict):
            raise MathIRValidationError(
                "MATH_IR_NOT_OBJECT", "math-ir-v2 formal_ir must be an object", "$.formal_ir"
            )
        root = self.normalizer.normalize(proposition.formal_ir)
        if len({item.expression_id for item in expression_items}) != len(expression_items):
            raise MathIRValidationError(
                "MATH_IR_DUPLICATE_EXPRESSION", "duplicate expression_id", "$.expressions"
            )
        if len({item.condition_id for item in condition_items}) != len(condition_items):
            raise MathIRValidationError(
                "MATH_IR_DUPLICATE_CONDITION", "duplicate condition_id", "$.conditions"
            )
        self.expressions = {item.expression_id: item for item in expression_items}
        self.conditions = {item.condition_id: item for item in condition_items}
        self._reference_stack = []
        self._load_symbols(symbol_items)
        binders: list[tuple[str, str, str]] = []
        bound: set[str] = set()
        for index, binder in enumerate(root["binders"]):
            symbol_ref = binder["symbol_ref"]
            if symbol_ref in bound:
                raise MathIRValidationError(
                    "MATH_IR_DUPLICATE_BINDER", symbol_ref, f"$.binders[{index}]"
                )
            bound.add(symbol_ref)
            if symbol_ref not in self.symbols:
                raise MathIRValidationError(
                    "MATH_IR_UNDECLARED_SYMBOL", symbol_ref, f"$.binders[{index}]"
                )
            type_info, _, lean_name = self.symbols[symbol_ref]
            declared_quantifier = next(
                (item.quantifier for item in symbol_items if item.symbol_id == symbol_ref), None
            )
            if declared_quantifier not in {None, "forall", "fixed"}:
                raise MathIRValidationError(
                    "MATH_IR_SCOPE_VIOLATION",
                    "top-level binder does not match symbol quantifier",
                    f"$.binders[{index}]",
                )
            binders.append((lean_name, type_info.lean(), symbol_ref))
        self.bound_symbols = bound
        hypotheses: list[tuple[str, str]] = []
        used_hypothesis_names: set[str] = {name for name, _, _ in binders}
        all_obligations: list[Obligation] = []
        available: set[str] = set()
        available_keys: set[str] = set()
        for index, item in enumerate(root["hypotheses"]):
            result = self._formula(item, path=f"$.hypotheses[{index}]")
            self._append_unique_obligations(all_obligations, result.obligations)
            text = result.text
            if text in available:
                continue
            ref = self._formula_reference(item)
            name = self._hypothesis_name(ref, len(hypotheses))
            name = self._unique_name(name, used_hypothesis_names)
            hypotheses.append((name, text))
            used_hypothesis_names.add(name)
            available.add(text)
            available_keys.update(self._formula_keys(item))
        for condition_id in proposition.assumption_refs:
            condition = self.conditions.get(condition_id)
            if condition is None:
                raise MathIRValidationError(
                    "MATH_IR_UNKNOWN_REFERENCE", condition_id, f"$.assumption_refs[{condition_id}]"
                )
            if condition.predicate_ir is None:
                raise MathIRValidationError(
                    "MATH_IR_UNKNOWN_REFERENCE",
                    condition_id,
                    f"$.conditions[{condition_id}].predicate_ir",
                )
            result = self._formula(condition.predicate_ir, path=f"$.conditions[{condition_id}]")
            self._append_unique_obligations(all_obligations, result.obligations)
            if result.text not in available:
                name = self._unique_name(
                    self._hypothesis_name(condition_id, len(hypotheses)),
                    used_hypothesis_names,
                )
                hypotheses.append((name, result.text))
                used_hypothesis_names.add(name)
                available.add(result.text)
            available_keys.update(self._formula_keys(condition.predicate_ir))
        goal = self._formula(root["goal"], path="$.goal")
        branch_results = self._branch_results(root["goal"], path="$.goal")
        compiled_branch_cases: list[CompiledBranchCase] = []
        if proposition.branch_cases:
            if len(branch_results) != len(proposition.branch_cases):
                raise MathIRValidationError(
                    "MATH_IR_BRANCH_STRUCTURE_MISMATCH",
                    "branch case count must match the top-level coverage disjunction",
                    "$.branch_cases",
                )
            for index, branch in enumerate(proposition.branch_cases):
                condition_result = self._branch_predicate(
                    branch.condition_expression_id,
                    path=f"$.branch_cases[{index}].condition_expression_id",
                )
                if condition_result.text != branch_results[index].text:
                    raise MathIRValidationError(
                        "MATH_IR_BRANCH_CONDITION_MISMATCH",
                        "branch condition must match the corresponding coverage branch",
                        f"$.branch_cases[{index}].condition_expression_id",
                    )
                conclusion: FormulaResult | None = None
                if branch.conclusion_expression_id is not None:
                    conclusion = self._branch_predicate(
                        branch.conclusion_expression_id,
                        path=f"$.branch_cases[{index}].conclusion_expression_id",
                    )
                self._append_unique_obligations(all_obligations, condition_result.obligations)
                if conclusion is not None:
                    self._append_unique_obligations(all_obligations, conclusion.obligations)
                compiled_branch_cases.append(
                    CompiledBranchCase(
                        branch.branch_id,
                        condition_result.text,
                        conclusion.text if conclusion is not None else None,
                    )
                )
        self._append_unique_obligations(all_obligations, goal.obligations)
        unresolved: list[Obligation] = []
        for obligation in all_obligations:
            if (
                obligation.predicate_text in available
                or self._predicate_key(obligation.predicate_ir) in available_keys
            ):
                continue
            unresolved.append(obligation)
            if allow_unresolved:
                continue
            raise MathIRValidationError(
                "MATH_IR_DIFFERENTIABILITY_UNDISCHARGED"
                if obligation.kind == "differentiability"
                else "MATH_IR_DIVISION_DOMAIN_UNDISCHARGED",
                obligation.predicate_text,
                obligation.path,
            )
        return CompiledProposition(
            proposition_id=proposition.proposition_id,
            binders=tuple(binders),
            hypotheses=tuple(hypotheses),
            goal=goal.text,
            obligations=tuple(all_obligations),
            unresolved_obligations=tuple(unresolved),
            branch_goals=tuple(item.text for item in branch_results),
            branch_cases=tuple(compiled_branch_cases),
        )

    def _branch_predicate(self, expression_id: str, *, path: str) -> FormulaResult:
        return self._formula(
            self.normalizer.normalize_formula(
                {"node": "predicate_ref", "expression_ref": expression_id},
                path=path,
            ),
            path=path,
        )

    def analyze_proposition(
        self,
        proposition: FormalPropositionCandidate,
        symbols: Iterable[SymbolInterpretationCandidate],
        expressions: Iterable[MathExpressionCandidate] = (),
        conditions: Iterable[ConditionCandidate] = (),
    ) -> CompiledProposition:
        return self.compile_proposition(
            proposition,
            symbols,
            expressions,
            conditions,
            allow_unresolved=True,
        )

    def check_expression(
        self,
        expression: dict[str, Any],
        symbols: Iterable[SymbolInterpretationCandidate],
    ) -> ExpressionResult:
        self._load_symbols(symbols)
        self.bound_symbols = None
        normalized = self.normalizer.normalize_expression(expression)
        return self._expression(normalized, expected=None, path="$")

    def check_formula(
        self,
        formula: dict[str, Any],
        symbols: Iterable[SymbolInterpretationCandidate],
        expressions: Iterable[MathExpressionCandidate] = (),
        conditions: Iterable[ConditionCandidate] = (),
    ) -> FormulaResult:
        self._load_symbols(symbols)
        self.bound_symbols = None
        expression_items = list(expressions)
        condition_items = list(conditions)
        if len({item.expression_id for item in expression_items}) != len(expression_items):
            raise MathIRValidationError(
                "MATH_IR_DUPLICATE_EXPRESSION", "duplicate expression_id", "$.expressions"
            )
        if len({item.condition_id for item in condition_items}) != len(condition_items):
            raise MathIRValidationError(
                "MATH_IR_DUPLICATE_CONDITION", "duplicate condition_id", "$.conditions"
            )
        self.expressions = {item.expression_id: item for item in expression_items}
        self.conditions = {item.condition_id: item for item in condition_items}
        self._reference_stack = []
        normalized = self.normalizer.normalize_formula(formula)
        return self._formula(normalized, path="$")

    def _load_symbols(self, symbols: Iterable[SymbolInterpretationCandidate]) -> None:
        symbol_items = tuple(symbols)
        self._symbol_candidates = symbol_items
        self.symbols = {}
        used: set[str] = set()
        for index, symbol in enumerate(symbol_items):
            if symbol.symbol_id in self.symbols:
                raise MathIRValidationError(
                    "MATH_IR_DUPLICATE_SYMBOL",
                    symbol.symbol_id,
                    f"$.symbols[{index}].symbol_id",
                )
            type_value = symbol.type_ir
            if type_value is None:
                raise MathIRValidationError(
                    "MATH_IR_TYPE_REQUIRED",
                    f"symbol {symbol.symbol_id} has no type_ir",
                    f"$.symbols[{index}].type_ir",
                )
            type_info = TypeInfo.from_value(type_value, path=f"$.symbols[{index}].type_ir")
            self._ensure_supported_type(type_info, f"$.symbols[{index}].type_ir")
            dimension = normalize_dimension(
                symbol.dimension_ir, path=f"$.symbols[{index}].dimension_ir"
            )
            if dimension is None:
                raise MathIRValidationError(
                    "MATH_IR_DIMENSION_UNKNOWN",
                    symbol.symbol_id,
                    f"$.symbols[{index}].dimension_ir",
                )
            if type_info.name == "Function":
                _function_dimension(dimension, path=f"$.symbols[{index}].dimension_ir")
            base = (
                symbol.formal_name
                if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", symbol.formal_name)
                else f"sym_{self._safe(symbol.symbol_id)}"
            )
            lean_name = base
            suffix = 2
            while lean_name in used:
                lean_name = f"{base}_{suffix}"
                suffix += 1
            used.add(lean_name)
            self.symbols[symbol.symbol_id] = (type_info, dimension, lean_name)

    @staticmethod
    def _ensure_supported_type(type_info: TypeInfo, path: str) -> None:
        if type_info.name == "Complex":
            raise MathIRValidationError("MATH_IR_UNSUPPORTED_TYPE", "Complex", path)
        if type_info.name == "Function":
            if len(type_info.arguments) != 1:
                raise MathIRValidationError(
                    "MATH_IR_UNSUPPORTED_TYPE",
                    "only unary functions are supported",
                    path,
                )
            if (
                type_info.arguments[0].name != "Real"
                or type_info.result is None
                or type_info.result.name != "Real"
            ):
                raise MathIRValidationError(
                    "MATH_IR_UNSUPPORTED_TYPE",
                    "only Real -> Real functions are supported",
                    path,
                )

    def validate_symbols(
        self, symbols: Iterable[SymbolInterpretationCandidate]
    ) -> dict[str, tuple[TypeInfo, Dimension, str]]:
        self._load_symbols(symbols)
        return dict(self.symbols)

    def _expression(
        self, node: dict[str, Any], expected: TypeInfo | None, path: str
    ) -> ExpressionResult:
        name = node["node"]
        if name == "var":
            try:
                type_info, dimension, lean_name = self.symbols[node["symbol_ref"]]
            except KeyError as exc:
                raise MathIRValidationError(
                    "MATH_IR_UNDECLARED_SYMBOL", node["symbol_ref"], path
                ) from exc
            if self.bound_symbols is not None and node["symbol_ref"] not in self.bound_symbols:
                raise MathIRValidationError(
                    "MATH_IR_SCOPE_VIOLATION",
                    node["symbol_ref"],
                    path,
                )
            self._ensure_expected(type_info, expected, path)
            return ExpressionResult(lean_name, type_info, dimension)
        if name == "int":
            if expected is not None and not expected.is_numeric:
                raise MathIRValidationError(
                    "MATH_IR_TYPE_MISMATCH", "integer literal requires a numeric type", path
                )
            if expected is not None and expected.name == "Nat" and node["value"] < 0:
                raise MathIRValidationError(
                    "MATH_IR_TYPE_MISMATCH", "Nat cannot contain a negative literal", path
                )
            type_info = expected if expected and expected.is_numeric else TypeInfo("Int")
            return ExpressionResult(str(node["value"]), type_info, {})
        if name == "rat":
            if expected is not None and expected.name not in {"Rat", "Real"}:
                raise MathIRValidationError(
                    "MATH_IR_TYPE_MISMATCH", "rational literal requires Rat or Real", path
                )
            type_info = (
                expected if expected and expected.name in {"Rat", "Real"} else TypeInfo("Rat")
            )
            numerator = node["numerator"]
            denominator = node["denominator"]
            text = f"(({numerator} : {type_info.lean()}) / ({denominator} : {type_info.lean()}))"
            return ExpressionResult(text, type_info, {})
        if name == "cast":
            target = TypeInfo.from_value(node["target_type"], path=f"{path}.target_type")
            self._ensure_supported_type(target, f"{path}.target_type")
            operand = self._expression(node["operand"], None, f"{path}.operand")
            if not self._is_widening(operand.type_info, target):
                raise MathIRValidationError(
                    "MATH_IR_EXPLICIT_CAST_REQUIRED", "invalid numeric cast", path
                )
            return ExpressionResult(
                f"({operand.text} : {target.lean()})",
                target,
                operand.dimension,
                operand.obligations,
            )
        if name in {"neg", "abs"}:
            operand = self._expression(node["operand"], expected, f"{path}.operand")
            if not operand.type_info.is_numeric:
                raise MathIRValidationError(
                    "MATH_IR_TYPE_MISMATCH", f"{name} requires a number", path
                )
            if name == "neg" and operand.type_info.name == "Nat":
                raise MathIRValidationError(
                    "MATH_IR_TYPE_MISMATCH", "Nat does not support mathematical negation", path
                )
            text = f"(-({operand.text}))" if name == "neg" else f"abs ({operand.text})"
            return ExpressionResult(text, operand.type_info, operand.dimension, operand.obligations)
        if name in {"add", "mul"}:
            operands = node["operands"]
            inferred_expected = expected
            if inferred_expected is None:
                for candidate in operands:
                    if not self._is_literal_node(candidate):
                        inferred_expected = self._expression(candidate, None, path).type_info
                        break
                if inferred_expected is None:
                    inferred_expected = TypeInfo(
                        "Rat" if any(self._literal_is_rat(item) for item in operands) else "Int"
                    )
            first = self._expression(operands[0], inferred_expected, f"{path}.operands[0]")
            results = [first]
            for index, item in enumerate(operands[1:], start=1):
                results.append(self._expression(item, first.type_info, f"{path}.operands[{index}]"))
            for item in results:
                if not item.type_info.equal(first.type_info):
                    if item.type_info.is_numeric and first.type_info.is_numeric:
                        raise MathIRValidationError(
                            "MATH_IR_EXPLICIT_CAST_REQUIRED",
                            "numeric operands require an explicit cast",
                            path,
                        )
                    raise MathIRValidationError(
                        "MATH_IR_TYPE_MISMATCH", "operands have different types", path
                    )
            if not first.type_info.is_numeric:
                raise MathIRValidationError(
                    "MATH_IR_TYPE_MISMATCH", f"{name} requires numeric operands", path
                )
            obligations = self._merge_obligations(results)
            if name == "add":
                dimension = results[0].dimension
                for item in results[1:]:
                    if dimension != item.dimension:
                        raise MathIRValidationError(
                            "MATH_IR_DIMENSION_MISMATCH", "sum dimensions differ", path
                        )
                text = " + ".join(f"({item.text})" for item in results)
            else:
                dimension = {}
                for item in results:
                    dimension = add_dimensions(dimension, item.dimension, path=path)
                text = " * ".join(f"({item.text})" for item in results)
            return ExpressionResult(f"({text})", first.type_info, dimension, obligations)
        if name in {"sub", "div"}:
            left_key, right_key = (
                ("left", "right") if name == "sub" else ("numerator", "denominator")
            )
            if (
                expected is None
                and self._is_literal_node(node[left_key])
                and self._is_literal_node(node[right_key])
            ):
                literal_type = TypeInfo(
                    "Rat"
                    if name == "div"
                    or self._literal_is_rat(node[left_key])
                    or self._literal_is_rat(node[right_key])
                    else "Int"
                )
                left = self._expression(node[left_key], literal_type, f"{path}.{left_key}")
                right = self._expression(node[right_key], literal_type, f"{path}.{right_key}")
            elif (
                expected is None
                and self._is_literal_node(node[left_key])
                and not self._is_literal_node(node[right_key])
            ):
                right = self._expression(node[right_key], None, f"{path}.{right_key}")
                left = self._expression(node[left_key], right.type_info, f"{path}.{left_key}")
            else:
                left = self._expression(node[left_key], expected, f"{path}.{left_key}")
                right = self._expression(node[right_key], left.type_info, f"{path}.{right_key}")
            if left.type_info != right.type_info:
                if left.type_info.is_numeric and right.type_info.is_numeric:
                    raise MathIRValidationError(
                        "MATH_IR_EXPLICIT_CAST_REQUIRED",
                        "numeric operands require an explicit cast",
                        path,
                    )
                raise MathIRValidationError(
                    "MATH_IR_TYPE_MISMATCH", f"{name} requires equal field types", path
                )
            if not left.type_info.is_numeric:
                raise MathIRValidationError(
                    "MATH_IR_TYPE_MISMATCH", f"{name} requires numeric operands", path
                )
            if name == "div" and left.type_info.name not in {"Rat", "Real"}:
                raise MathIRValidationError(
                    "MATH_IR_TYPE_MISMATCH", f"{name} requires equal field types", path
                )
            obligations_list = list(self._merge_obligations([left, right]))
            if name == "sub":
                if left.dimension != right.dimension:
                    raise MathIRValidationError(
                        "MATH_IR_DIMENSION_MISMATCH", "subtraction dimensions differ", path
                    )
                return ExpressionResult(
                    f"(({left.text}) - ({right.text}))",
                    left.type_info,
                    left.dimension,
                    tuple(obligations_list),
                )
            dimension = subtract_dimensions(left.dimension, right.dimension, path=path)
            obligation_ir = {
                "node": "ne",
                "left": node[right_key],
                "right": {"node": "int", "value": 0},
            }
            obligation_text = f"({right.text} ≠ 0)"
            if not self._is_nonzero_constant(node[right_key]):
                obligations_list.append(
                    Obligation("division-domain", obligation_ir, obligation_text, path)
                )
            return ExpressionResult(
                f"(({left.text}) / ({right.text}))",
                left.type_info,
                dimension,
                tuple(obligations_list),
            )
        if name == "pow_nat":
            base = self._expression(node["base"], expected, f"{path}.base")
            if not base.type_info.is_numeric:
                raise MathIRValidationError(
                    "MATH_IR_TYPE_MISMATCH", "power requires a number", path
                )
            dimension = scale_dimension(base.dimension, node["exponent"], path=path)
            return ExpressionResult(
                f"(({base.text}) ^ {node['exponent']})", base.type_info, dimension, base.obligations
            )
        if name == "app":
            function = self._expression(node["function"], None, f"{path}.function")
            if function.type_info.name != "Function" or function.type_info.result is None:
                raise MathIRValidationError(
                    "MATH_IR_TYPE_MISMATCH", "application requires a function", path
                )
            if len(function.type_info.arguments) != len(node["arguments"]):
                raise MathIRValidationError(
                    "MATH_IR_FUNCTION_ARITY_MISMATCH", "wrong number of arguments", path
                )
            args = [
                self._expression(item, arg_type, f"{path}.arguments[{index}]")
                for index, (item, arg_type) in enumerate(
                    zip(node["arguments"], function.type_info.arguments)
                )
            ]
            obligations = self._merge_obligations([function, *args])
            argument_dimensions, result_dimension = _function_dimension(
                function.dimension, path=path
            )
            for index, item in enumerate(args):
                if item.dimension != argument_dimensions[index]:
                    raise MathIRValidationError(
                        "MATH_IR_DIMENSION_MISMATCH",
                        "function argument dimension does not match declaration",
                        f"{path}.arguments[{index}]",
                    )
            return ExpressionResult(
                f"{function.text} {' '.join(f'({item.text})' for item in args)}",
                function.type_info.result,
                result_dimension,
                obligations,
            )
        if name == "deriv":
            function = self._expression(node["function"], None, f"{path}.function")
            at = self._expression(node["at"], TypeInfo("Real"), f"{path}.at")
            expected_function = TypeInfo("Function", (TypeInfo("Real"),), TypeInfo("Real"))
            if function.type_info != expected_function or at.type_info != TypeInfo("Real"):
                raise MathIRValidationError(
                    "MATH_IR_DERIVATIVE_TYPE_MISMATCH", "deriv requires Real -> Real and Real", path
                )
            function_arguments, function_result_dimension = _function_dimension(
                function.dimension, path=f"{path}.function"
            )
            if len(function_arguments) != 1 or at.dimension != function_arguments[0]:
                raise MathIRValidationError(
                    "MATH_IR_DIMENSION_MISMATCH",
                    "derivative requires a dimensioned Real argument",
                    path,
                )
            derivative_dimension = subtract_dimensions(
                function_result_dimension, at.dimension, path=path
            )
            obligations_list = list(self._merge_obligations([function, at]))
            obligations_list.append(
                Obligation(
                    "differentiability",
                    {"node": "differentiable_at", "function": node["function"], "at": node["at"]},
                    f"DifferentiableAt ℝ {function.text} {at.text}",
                    path,
                )
            )
            return ExpressionResult(
                f"deriv {function.text} {at.text}",
                TypeInfo("Real"),
                derivative_dimension,
                tuple(obligations_list),
            )
        raise MathIRValidationError("MATH_IR_UNKNOWN_NODE", name, path)

    def _formula(self, node: dict[str, Any], *, path: str) -> FormulaResult:
        name = node["node"]
        if name in {"eq", "ne", "lt", "le", "gt", "ge"}:
            if node["left"].get("node") == "int" and node["right"].get("node") == "rat":
                right = self._expression(node["right"], None, f"{path}.right")
                left = self._expression(node["left"], right.type_info, f"{path}.left")
            elif self._is_literal_node(node["left"]) and not self._is_literal_node(node["right"]):
                right = self._expression(node["right"], None, f"{path}.right")
                left = self._expression(node["left"], right.type_info, f"{path}.left")
            else:
                left = self._expression(node["left"], None, f"{path}.left")
                right = self._expression(node["right"], left.type_info, f"{path}.right")
            if left.type_info != right.type_info:
                if left.type_info.is_numeric and right.type_info.is_numeric:
                    raise MathIRValidationError(
                        "MATH_IR_EXPLICIT_CAST_REQUIRED",
                        "predicate sides require an explicit cast",
                        path,
                    )
                raise MathIRValidationError(
                    "MATH_IR_TYPE_MISMATCH", "predicate sides have different types", path
                )
            if left.dimension != right.dimension:
                raise MathIRValidationError(
                    "MATH_IR_DIMENSION_MISMATCH", "predicate dimensions differ", path
                )
            if name in {"lt", "le", "gt", "ge"} and not left.type_info.is_ordered:
                raise MathIRValidationError(
                    "MATH_IR_TYPE_MISMATCH", "ordered comparison requires an ordered type", path
                )
            return FormulaResult(
                f"({left.text} {self._predicate_operator(name)} {right.text})",
                self._merge_obligations([left, right]),
            )
        if name == "differentiable_at":
            function = self._expression(node["function"], None, f"{path}.function")
            at = self._expression(node["at"], TypeInfo("Real"), f"{path}.at")
            expected = TypeInfo("Function", (TypeInfo("Real"),), TypeInfo("Real"))
            if function.type_info != expected:
                raise MathIRValidationError(
                    "MATH_IR_DERIVATIVE_TYPE_MISMATCH",
                    "differentiability requires Real -> Real",
                    path,
                )
            function_arguments, _ = _function_dimension(function.dimension, path=f"{path}.function")
            if at.dimension != function_arguments[0]:
                raise MathIRValidationError(
                    "MATH_IR_DIMENSION_MISMATCH",
                    "differentiability point dimension does not match function argument",
                    path,
                )
            return FormulaResult(
                f"DifferentiableAt ℝ {function.text} {at.text}",
                self._merge_obligations([function, at]),
            )
        if name in {"approx_abs", "approx_rel"}:
            left = self._expression(node["left"], TypeInfo("Real"), f"{path}.left")
            right = self._expression(node["right"], TypeInfo("Real"), f"{path}.right")
            tolerance = self._expression(node["tolerance"], TypeInfo("Real"), f"{path}.tolerance")
            if left.dimension != right.dimension:
                raise MathIRValidationError(
                    "MATH_IR_DIMENSION_MISMATCH", "approximation sides differ", path
                )
            if name == "approx_abs":
                if tolerance.dimension != left.dimension:
                    raise MathIRValidationError(
                        "MATH_IR_DIMENSION_MISMATCH", "absolute tolerance has wrong dimension", path
                    )
                text = (
                    f"(abs ({left.text} - {right.text}) ≤ {tolerance.text} ∧ {tolerance.text} ≥ 0)"
                )
                obligations_list = list(self._merge_obligations([left, right, tolerance]))
            else:
                if tolerance.dimension != {}:
                    raise MathIRValidationError(
                        "MATH_IR_DIMENSION_MISMATCH",
                        "relative tolerance is not dimensionless",
                        path,
                    )
                text = f"(abs ({left.text} - {right.text}) / abs ({right.text}) ≤ {tolerance.text} ∧ {tolerance.text} ≥ 0 ∧ {right.text} ≠ 0)"
                obligations_list = list(self._merge_obligations([left, right, tolerance]))
                if not self._is_nonzero_constant(node["right"]):
                    obligations_list.append(
                        Obligation(
                            "division-domain",
                            {
                                "node": "ne",
                                "left": node["right"],
                                "right": {"node": "int", "value": 0},
                            },
                            f"({right.text} ≠ 0)",
                            path,
                        )
                    )
            return FormulaResult(text, tuple(obligations_list))
        if name in {"predicate_ref", "condition_ref"}:
            if name == "predicate_ref":
                reference_id = node["expression_ref"]
                reference_key = (name, reference_id)
                if reference_key in self._reference_stack:
                    raise MathIRValidationError(
                        "MATH_IR_REFERENCE_CYCLE",
                        reference_id,
                        path,
                    )
                expression = self.expressions.get(reference_id)
                if expression is None:
                    raise MathIRValidationError("MATH_IR_UNKNOWN_REFERENCE", reference_id, path)
                if expression.role != "predicate":
                    raise MathIRValidationError(
                        "MATH_IR_TYPE_MISMATCH", "expression reference is not a predicate", path
                    )
                self._reference_stack.append(reference_key)
                try:
                    return self._formula(
                        self.normalizer.normalize_predicate(
                            expression.math_ir,
                            path=f"$.expressions[{expression.expression_id}]",
                        ),
                        path=path,
                    )
                finally:
                    self._reference_stack.pop()
            reference_id = node["condition_id"]
            reference_key = (name, reference_id)
            if reference_key in self._reference_stack:
                raise MathIRValidationError("MATH_IR_REFERENCE_CYCLE", reference_id, path)
            condition = self.conditions.get(reference_id)
            if condition is None or condition.predicate_ir is None:
                raise MathIRValidationError("MATH_IR_UNKNOWN_REFERENCE", reference_id, path)
            self._reference_stack.append(reference_key)
            try:
                return self._formula(
                    self.normalizer.normalize_formula(
                        condition.predicate_ir,
                        path=f"$.conditions[{condition.condition_id}]",
                    ),
                    path=path,
                )
            finally:
                self._reference_stack.pop()
        if name == "false":
            return FormulaResult("False")
        if name == "not":
            operand = self._formula(node["operand"], path=f"{path}.operand")
            return FormulaResult(f"¬({operand.text})", operand.obligations)
        if name in {"and", "or"}:
            results = [
                self._formula(item, path=f"{path}.operands[{index}]")
                for index, item in enumerate(node["operands"])
            ]
            operator = " ∧ " if name == "and" else " ∨ "
            return FormulaResult(
                f"({operator.join(item.text for item in results)})",
                self._merge_obligations(results),
            )
        if name == "implies":
            premises = [
                self._formula(item, path=f"{path}.premises[{index}]")
                for index, item in enumerate(node["premises"])
            ]
            conclusion = self._formula(node["conclusion"], path=f"{path}.conclusion")
            return FormulaResult(
                f"({' → '.join(item.text for item in premises)} → {conclusion.text})",
                self._merge_obligations([*premises, conclusion]),
            )
        if name == "iff":
            left_result = self._formula(node["left"], path=f"{path}.left")
            right_result = self._formula(node["right"], path=f"{path}.right")
            return FormulaResult(
                f"({left_result.text} ↔ {right_result.text})",
                self._merge_obligations([left_result, right_result]),
            )
        if name in {"forall", "exists"}:
            binder_items: list[tuple[str, str, str]] = []
            local_refs: set[str] = set()
            for index, binder in enumerate(node["binders"]):
                symbol_ref = binder["symbol_ref"]
                binder_path = f"{path}.binders[{index}]"
                if symbol_ref in local_refs or (
                    self.bound_symbols is not None and symbol_ref in self.bound_symbols
                ):
                    raise MathIRValidationError(
                        "MATH_IR_SCOPE_VIOLATION",
                        "symbol is rebound in an overlapping scope",
                        binder_path,
                    )
                if symbol_ref not in self.symbols:
                    raise MathIRValidationError(
                        "MATH_IR_UNDECLARED_SYMBOL", symbol_ref, binder_path
                    )
                declared_quantifier = self._symbol_quantifier(symbol_ref)
                if name == "exists" and declared_quantifier not in {None, "exists"}:
                    raise MathIRValidationError(
                        "MATH_IR_SCOPE_VIOLATION",
                        "exists binder does not match symbol quantifier",
                        binder_path,
                    )
                if name == "forall" and declared_quantifier not in {None, "forall", "fixed"}:
                    raise MathIRValidationError(
                        "MATH_IR_SCOPE_VIOLATION",
                        "forall binder does not match symbol quantifier",
                        binder_path,
                    )
                type_info, _, lean_name = self.symbols[symbol_ref]
                binder_items.append((lean_name, type_info.lean(), symbol_ref))
                local_refs.add(symbol_ref)
            with self._bound_scope(local_refs):
                body_result = self._formula(node["body"], path=f"{path}.body")
            quantifier = "∀" if name == "forall" else "∃"
            binders_text = " ".join(
                f"({lean_name} : {type_name})" for lean_name, type_name, _ in binder_items
            )
            return FormulaResult(
                f"{quantifier} {binders_text}, {body_result.text}", body_result.obligations
            )
        raise MathIRValidationError("MATH_IR_UNKNOWN_NODE", name, path)

    def _branch_results(self, node: dict[str, Any], *, path: str) -> tuple[FormulaResult, ...]:
        """Expose top-level disjuncts for the branching task template.

        The disjunction has already been type-checked by ``_formula``.  Keeping
        the checked branch texts on the compiled proposition lets the task
        layer create coverage and exclusivity tasks without reparsing Lean
        strings or consulting source formula IDs.
        """
        if node.get("node") != "or":
            return ()
        return tuple(
            self._formula(item, path=f"{path}.operands[{index}]")
            for index, item in enumerate(node["operands"])
        )

    @staticmethod
    def _predicate_operator(name: str) -> str:
        return {"eq": "=", "ne": "≠", "lt": "<", "le": "≤", "gt": ">", "ge": "≥"}[name]

    @staticmethod
    def _merge_obligations(
        results: Iterable[ExpressionResult | FormulaResult],
    ) -> tuple[Obligation, ...]:
        output: list[Obligation] = []
        seen: set[tuple[str, str]] = set()
        for result in results:
            for item in result.obligations:
                key = (
                    item.kind,
                    canonical_json(MathIRNormalizer().normalize_formula(item.predicate_ir)),
                )
                if key not in seen:
                    seen.add(key)
                    output.append(item)
        return tuple(output)

    @staticmethod
    def _append_unique_obligations(target: list[Obligation], values: Iterable[Obligation]) -> None:
        seen = {
            (item.kind, canonical_json(MathIRNormalizer().normalize_formula(item.predicate_ir)))
            for item in target
        }
        for item in values:
            key = (
                item.kind,
                canonical_json(MathIRNormalizer().normalize_formula(item.predicate_ir)),
            )
            if key not in seen:
                seen.add(key)
                target.append(item)

    @staticmethod
    def _ensure_expected(actual: TypeInfo, expected: TypeInfo | None, path: str) -> None:
        if expected is not None and actual != expected:
            if (
                actual.is_numeric
                and expected.is_numeric
                and (
                    MathIRCompiler._is_widening(actual, expected)
                    or MathIRCompiler._is_widening(expected, actual)
                )
            ):
                raise MathIRValidationError(
                    "MATH_IR_EXPLICIT_CAST_REQUIRED",
                    f"explicit cast required from {actual.lean()} to {expected.lean()}",
                    path,
                )
            raise MathIRValidationError(
                "MATH_IR_TYPE_MISMATCH", f"expected {expected.lean()}, got {actual.lean()}", path
            )

    @staticmethod
    def _is_widening(source: TypeInfo, target: TypeInfo) -> bool:
        order = {"Nat": 0, "Int": 1, "Rat": 2, "Real": 3}
        return (
            source.name in order
            and target.name in order
            and order[source.name] <= order[target.name]
        )

    @staticmethod
    def _is_nonzero_constant(node: dict[str, Any]) -> bool:
        value = MathIRCompiler._constant_value(node)
        return value is not None and value != 0

    @staticmethod
    def _constant_value(node: dict[str, Any]) -> Fraction | None:
        name = node.get("node")
        if name == "int" and isinstance(node.get("value"), int):
            return Fraction(node["value"])
        if (
            name == "rat"
            and isinstance(node.get("numerator"), int)
            and isinstance(node.get("denominator"), int)
        ):
            return Fraction(node["numerator"], node["denominator"])
        if name == "neg" and isinstance(node.get("operand"), dict):
            value = MathIRCompiler._constant_value(node["operand"])
            return -value if value is not None else None
        if name in {"add", "mul"} and isinstance(node.get("operands"), list):
            values = [MathIRCompiler._constant_value(item) for item in node["operands"]]
            if any(item is None for item in values):
                return None
            result = Fraction(0) if name == "add" else Fraction(1)
            for item in values:
                assert item is not None
                result = result + item if name == "add" else result * item
            return result
        if name == "sub":
            left = MathIRCompiler._constant_value(node.get("left", {}))
            right = MathIRCompiler._constant_value(node.get("right", {}))
            return left - right if left is not None and right is not None else None
        if name == "div":
            left = MathIRCompiler._constant_value(node.get("numerator", {}))
            right = MathIRCompiler._constant_value(node.get("denominator", {}))
            if left is None or right is None or right == 0:
                return None
            return left / right
        if name == "pow_nat":
            base = MathIRCompiler._constant_value(node.get("base", {}))
            exponent = node.get("exponent")
            if base is None or not isinstance(exponent, int) or exponent < 0:
                return None
            return base**exponent
        return None

    @staticmethod
    def _is_literal_node(node: dict[str, Any]) -> bool:
        if node.get("node") in {"int", "rat"}:
            return True
        return (
            node.get("node") == "neg"
            and isinstance(node.get("operand"), dict)
            and MathIRCompiler._is_literal_node(node["operand"])
        )

    @staticmethod
    def _literal_is_rat(node: dict[str, Any]) -> bool:
        if node.get("node") == "rat":
            return True
        return (
            node.get("node") == "neg"
            and isinstance(node.get("operand"), dict)
            and MathIRCompiler._literal_is_rat(node["operand"])
        )

    @staticmethod
    def _safe(value: str) -> str:
        cleaned = re.sub(r"[^A-Za-z0-9_]", "_", value)
        return cleaned or "symbol"

    @classmethod
    def _hypothesis_name(cls, ref: str | None, index: int) -> str:
        return f"h_{cls._safe(ref)}" if ref else f"h_{index}"

    @staticmethod
    def _unique_name(base: str, used: set[str]) -> str:
        candidate = base
        suffix = 2
        while candidate in used:
            candidate = f"{base}_{suffix}"
            suffix += 1
        return candidate

    @staticmethod
    def _formula_reference(node: dict[str, Any]) -> str | None:
        if node.get("node") == "predicate_ref":
            return str(node.get("expression_ref"))
        if node.get("node") == "condition_ref":
            return str(node.get("condition_id"))
        return None

    @contextmanager
    def _bound_scope(self, local_refs: set[str]) -> Iterator[None]:
        previous = self.bound_symbols
        current = set(previous or ())
        current.update(local_refs)
        self.bound_symbols = current
        try:
            yield
        finally:
            self.bound_symbols = previous

    def _formula_keys(self, node: dict[str, Any]) -> set[str]:
        """Return canonical keys for atomic predicates available as assumptions."""
        if node.get("node") == "predicate_ref":
            expression = self.expressions.get(str(node.get("expression_ref")))
            if expression is None or expression.role != "predicate":
                return set()
            return {self._predicate_key(expression.math_ir)}
        if node.get("node") == "condition_ref":
            condition = self.conditions.get(str(node.get("condition_id")))
            if condition is None or condition.predicate_ir is None:
                return set()
            return {self._predicate_key(condition.predicate_ir)}
        if node.get("node") in {"and", "or"}:
            keys: set[str] = set()
            for item in node.get("operands", []):
                keys.update(self._formula_keys(item))
            return keys
        if node.get("node") in {
            "eq",
            "ne",
            "lt",
            "le",
            "gt",
            "ge",
            "differentiable_at",
            "approx_abs",
            "approx_rel",
        }:
            return {self._predicate_key(node)}
        return set()

    def _predicate_key(self, node: dict[str, Any]) -> str:
        normalized = (
            self.normalizer.normalize_predicate(node)
            if node.get("node") in _PREDICATE_FIELDS
            else self.normalizer.normalize_formula(node)
        )
        return canonical_json(normalized)

    def _symbol_quantifier(self, symbol_ref: str) -> str | None:
        # The compiler stores only typed symbol data; quantifier is consulted
        # from the original candidate registry when nested binders are used.
        for candidate in getattr(self, "_symbol_candidates", ()):
            if candidate.symbol_id == symbol_ref:
                return candidate.quantifier
        return None


class MathIRTypeChecker:
    def __init__(self, compiler: MathIRCompiler | None = None) -> None:
        self.compiler = compiler or MathIRCompiler()

    def check(
        self, expression: dict[str, Any], symbols: Iterable[SymbolInterpretationCandidate]
    ) -> ExpressionResult:
        return self.compiler.check_expression(expression, symbols)

    def check_formula(
        self,
        formula: dict[str, Any],
        symbols: Iterable[SymbolInterpretationCandidate],
        expressions: Iterable[MathExpressionCandidate] = (),
        conditions: Iterable[ConditionCandidate] = (),
    ) -> FormulaResult:
        return self.compiler.check_formula(formula, symbols, expressions, conditions)


class DimensionChecker(MathIRTypeChecker):
    def check_formula(
        self,
        formula: dict[str, Any],
        symbols: Iterable[SymbolInterpretationCandidate],
        expressions: Iterable[MathExpressionCandidate] = (),
        conditions: Iterable[ConditionCandidate] = (),
    ) -> FormulaResult:
        return self.compiler.check_formula(formula, symbols, expressions, conditions)


class WellDefinednessAnalyzer:
    def collect(self, result: ExpressionResult | FormulaResult) -> tuple[Obligation, ...]:
        return result.obligations

    def unresolved(
        self,
        result: ExpressionResult | FormulaResult,
        confirmed_predicates: Iterable[dict[str, Any]] = (),
    ) -> tuple[Obligation, ...]:
        available = {
            canonical_json(MathIRNormalizer().normalize_formula(item))
            for item in confirmed_predicates
        }
        return tuple(
            item
            for item in result.obligations
            if canonical_json(MathIRNormalizer().normalize_formula(item.predicate_ir))
            not in available
        )


def canonical_math_ir(value: dict[str, Any]) -> str:
    normalizer = MathIRNormalizer()
    if isinstance(value, dict) and value.get("ir_version") == "math-ir-v2":
        normalized = normalizer.normalize(value)
    elif isinstance(value, dict) and value.get("node") in _TERM_FIELDS:
        normalized = normalizer.normalize_expression(value)
    elif isinstance(value, dict) and value.get("node") in _PREDICATE_FIELDS | _FORMULA_FIELDS:
        normalized = normalizer.normalize_formula(value)
    else:
        normalized = normalizer.normalize(value)
    return canonical_json(normalized)


__all__ = [
    "CompiledProposition",
    "DimensionChecker",
    "ExpressionResult",
    "FormulaResult",
    "MathIRCompiler",
    "MathIRNormalizer",
    "MathIRTypeChecker",
    "MathIRValidationError",
    "Obligation",
    "TypeInfo",
    "WellDefinednessAnalyzer",
    "canonical_math_ir",
]
