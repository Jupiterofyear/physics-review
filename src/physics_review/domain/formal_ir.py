import re
from typing import Any

from physics_review.domain.versioning import canonical_json


class FormalIRParser:
    _OPERATORS = {
        "implication",
        "coverage",
        "branch-conclusion",
        "contradiction",
        "mutual-exclusion",
        "equivalence",
        "approximation",
        "numeric-estimate",
        "atom",
        "and",
        "or",
        "not",
        "false",
    }
    _ALLOWED_KEYS = {
        "operator",
        "kind",
        "type",
        "op",
        "assumptions",
        "premises",
        "conclusion",
        "branches",
        "branch",
        "left",
        "right",
        "expression",
        "tolerance",
        "operands",
        "operand",
        "value",
        "mutually_exclusive",
    }

    def parse(self, value: dict[str, Any] | str) -> dict[str, Any]:
        if isinstance(value, str):
            return self._parse_text(value)
        if not isinstance(value, dict):
            raise ValueError("FORMAL_IR_NOT_OBJECT")
        unknown = set(value) - self._ALLOWED_KEYS
        if unknown:
            raise ValueError("FORMAL_IR_UNKNOWN_FIELD: " + ", ".join(sorted(unknown)))
        operator = value.get("operator", value.get("kind", value.get("type", value.get("op"))))
        if not isinstance(operator, str) or operator not in self._OPERATORS:
            raise ValueError("FORMAL_IR_UNKNOWN_OPERATOR")
        normalized: dict[str, Any] = {"operator": operator}
        for key in sorted(set(value) - {"operator", "kind", "type", "op"}):
            item = value[key]
            if key in {
                "assumptions",
                "premises",
                "branches",
                "operands",
            }:
                if not isinstance(item, list) or not all(
                    isinstance(ref, str) and ref for ref in item
                ):
                    raise ValueError(f"FORMAL_IR_INVALID_LIST: {key}")
                normalized[key] = list(item)
            elif key in {
                "conclusion",
                "branch",
                "left",
                "right",
                "expression",
                "tolerance",
                "operand",
                "value",
            }:
                if not isinstance(item, str) or not item:
                    raise ValueError(f"FORMAL_IR_INVALID_VALUE: {key}")
                normalized[key] = item
            elif key == "mutually_exclusive":
                if not isinstance(item, bool):
                    raise ValueError("FORMAL_IR_INVALID_VALUE: mutually_exclusive")
                normalized[key] = item
        self._validate_shape(operator, normalized)
        return normalized

    def normalize(self, value: dict[str, Any] | str) -> dict[str, Any]:
        return self.parse(value)

    def canonical(self, value: dict[str, Any] | str) -> str:
        return canonical_json(self.parse(value))

    @staticmethod
    def _validate_shape(operator: str, value: dict[str, Any]) -> None:
        if operator in {"implication", "equivalence", "approximation", "numeric-estimate"}:
            if "conclusion" not in value and not ({"left", "right"} <= set(value)):
                raise ValueError(f"FORMAL_IR_CONCLUSION_REQUIRED: {operator}")
        if operator == "coverage" and len(value.get("branches", [])) < 2:
            raise ValueError("FORMAL_IR_COVERAGE_REQUIRES_TWO_BRANCHES")
        if operator == "branch-conclusion" and "branch" not in value:
            raise ValueError("FORMAL_IR_BRANCH_REQUIRED")
        if operator == "mutual-exclusion" and not ({"left", "right"} <= set(value)):
            raise ValueError("FORMAL_IR_MUTEX_SIDES_REQUIRED")
        if operator in {"and", "or"} and len(value.get("operands", [])) < 2:
            raise ValueError(f"FORMAL_IR_OPERANDS_REQUIRED: {operator}")
        if operator == "not" and "operand" not in value:
            raise ValueError("FORMAL_IR_OPERAND_REQUIRED: not")
        if operator == "atom" and "value" not in value:
            raise ValueError("FORMAL_IR_VALUE_REQUIRED: atom")

    @classmethod
    def _parse_text(cls, value: str) -> dict[str, Any]:
        tokens = re.findall(r"->|[()!&|]|[A-Za-z0-9_.:+\-]+", value.strip())
        if not tokens or "".join(tokens) == "":
            raise ValueError("FORMAL_IR_EMPTY")
        if "".join(tokens).replace("->", "") == "" and len(tokens) == 1:
            raise ValueError("FORMAL_IR_EMPTY")
        position = 0

        def parse_atom() -> dict[str, Any]:
            nonlocal position
            if position >= len(tokens):
                raise ValueError("FORMAL_IR_UNEXPECTED_END")
            token = tokens[position]
            if token == "!":
                position += 1
                return {"operator": "not", "operand": parse_atom()["value"]}
            if token == "(":
                position += 1
                result = parse_implication()
                if position >= len(tokens) or tokens[position] != ")":
                    raise ValueError("FORMAL_IR_MISSING_CLOSE")
                position += 1
                return result
            if token in {"->", "&", "|", ")"}:
                raise ValueError("FORMAL_IR_UNEXPECTED_TOKEN")
            position += 1
            return {"operator": "atom", "value": token}

        def parse_and() -> dict[str, Any]:
            nonlocal position
            operands = [parse_atom()]
            while position < len(tokens) and tokens[position] == "&":
                position += 1
                operands.append(parse_atom())
            return operands[0] if len(operands) == 1 else {"operator": "and", "operands": operands}

        def parse_or() -> dict[str, Any]:
            nonlocal position
            operands = [parse_and()]
            while position < len(tokens) and tokens[position] == "|":
                position += 1
                operands.append(parse_and())
            return operands[0] if len(operands) == 1 else {"operator": "or", "operands": operands}

        def parse_implication() -> dict[str, Any]:
            nonlocal position
            left = parse_or()
            if position < len(tokens) and tokens[position] == "->":
                position += 1
                return {
                    "operator": "implication",
                    "left": cls._atom_value(left),
                    "right": cls._atom_value(parse_implication()),
                }
            return left

        parsed = parse_implication()
        if position != len(tokens):
            raise ValueError("FORMAL_IR_TRAILING_TOKENS")
        return cls().parse(parsed)

    @staticmethod
    def _atom_value(value: dict[str, Any]) -> str:
        if value.get("operator") == "atom":
            return str(value["value"])
        return canonical_json(value)
