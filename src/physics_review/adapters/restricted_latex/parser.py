from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass


class RestrictedLatexError(ValueError):
    def __init__(self, code: str, message: str, position: int = 0) -> None:
        self.code = code
        self.position = position
        super().__init__(f"{code} at {position}: {message}")


@dataclass(frozen=True)
class _Token:
    kind: str
    value: str
    position: int


class RestrictedMathLatexParser:
    """Parse only the documented, fully-consumed LaTeX subset into math-ir-v2 nodes."""

    _commands = {
        "cdot": "*",
        "times": "*",
        "ne": "!=",
        "neq": "!=",
        "le": "<=",
        "leq": "<=",
        "ge": ">=",
        "geq": ">=",
        "land": "&&",
        "lor": "||",
        "neg": "!",
        "to": "->",
        "leftrightarrow": "<->",
        "lvert": "|",
        "rvert": "|",
        "lVert": "|",
        "rVert": "|",
        "left": "",
        "right": "",
    }

    def parse(
        self,
        raw: str,
        symbols: Mapping[str, str] | Iterable[tuple[str, str]] | None = None,
    ) -> dict:
        if not isinstance(raw, str) or not raw.strip():
            raise RestrictedLatexError("LATEX_SUBSET_EMPTY", "formula is empty")
        self._symbols = self._symbol_mapping(symbols)
        body = self._strip_delimiters(raw.strip())
        if not body:
            raise RestrictedLatexError("LATEX_SUBSET_EMPTY", "formula is empty")
        self._tokens = self._tokenize(body)
        self._index = 0
        result = self._parse_formula()
        if self._peek().kind != "EOF":
            token = self._peek()
            raise RestrictedLatexError("LATEX_SUBSET_UNCONSUMED_INPUT", token.value, token.position)
        return result

    def _parse_formula(self) -> dict:
        left = self._parse_or()
        if self._peek().value == "->":
            self._take()
            return {"node": "implies", "premises": [left], "conclusion": self._parse_formula()}
        if self._peek().value == "<->":
            self._take()
            return {"node": "iff", "left": left, "right": self._parse_formula()}
        return left

    def _parse_or(self) -> dict:
        value = self._parse_and()
        while self._peek().value == "||":
            self._take()
            value = {"node": "or", "operands": [value, self._parse_and()]}
        return value

    def _parse_and(self) -> dict:
        value = self._parse_not_formula()
        while self._peek().value == "&&":
            self._take()
            value = {"node": "and", "operands": [value, self._parse_not_formula()]}
        return value

    def _parse_not_formula(self) -> dict:
        if self._peek().value == "!":
            self._take()
            return {"node": "not", "operand": self._parse_not_formula()}
        return self._parse_comparison()

    def _parse_comparison(self) -> dict:
        left = self._parse_add()
        token = self._peek()
        if token.value not in {"=", "!=", "<", "<=", ">", ">="}:
            return left
        self._take()
        right = self._parse_add()
        return {
            "node": {"=": "eq", "!=": "ne", "<": "lt", "<=": "le", ">": "gt", ">=": "ge"}[
                token.value
            ],
            "left": left,
            "right": right,
        }

    def _parse_add(self) -> dict:
        value = self._parse_mul()
        while self._peek().value in {"+", "-"}:
            operator = self._take().value
            right = self._parse_mul()
            value = (
                {"node": "add" if operator == "+" else "sub", "operands": [value, right]}
                if operator == "+"
                else {"node": "sub", "left": value, "right": right}
            )
        return value

    def _parse_mul(self) -> dict:
        value = self._parse_power()
        while self._peek().value in {"*", "/"}:
            operator = self._take().value
            right = self._parse_power()
            if operator == "*":
                value = {"node": "mul", "operands": [value, right]}
            else:
                value = {
                    "node": "div",
                    "division_semantics": "partial",
                    "numerator": value,
                    "denominator": right,
                }
        if self._peek().kind in {"IDENT", "NUMBER"} or self._peek().value in {"(", "{"}:
            token = self._peek()
            raise RestrictedLatexError(
                "LATEX_SUBSET_AMBIGUOUS_JUXTAPOSITION", token.value, token.position
            )
        return value

    def _parse_power(self) -> dict:
        value = self._parse_unary()
        if self._peek().value == "^":
            self._take()
            grouped = self._peek().value == "{"
            if grouped:
                self._take()
            token = self._take()
            if token.kind != "NUMBER" or not token.value.isdigit():
                raise RestrictedLatexError(
                    "LATEX_SUBSET_POWER_NOT_NATURAL", token.value, token.position
                )
            if grouped:
                if self._peek().value != "}":
                    token = self._peek()
                    raise RestrictedLatexError("LATEX_SUBSET_UNCLOSED_GROUP", "}", token.position)
                self._take()
            value = {"node": "pow_nat", "base": value, "exponent": int(token.value)}
        return value

    def _parse_unary(self) -> dict:
        if self._peek().value == "-":
            self._take()
            return {"node": "neg", "operand": self._parse_unary()}
        return self._parse_atom()

    def _parse_atom(self) -> dict:
        token = self._take()
        if token.kind == "NUMBER":
            return {"node": "int", "value": int(token.value)}
        if token.kind == "IDENT":
            if token.value not in self._symbols:
                raise RestrictedLatexError(
                    "LATEX_SUBSET_UNDECLARED_SYMBOL", token.value, token.position
                )
            return {"node": "var", "symbol_ref": self._symbols[token.value]}
        if token.value == "\\frac":
            numerator = self._parse_group()
            denominator = self._parse_group()
            return {
                "node": "div",
                "division_semantics": "partial",
                "numerator": numerator,
                "denominator": denominator,
            }
        if token.value == "|":
            value = self._parse_formula()
            if self._peek().value != "|":
                raise RestrictedLatexError("LATEX_SUBSET_UNCLOSED_ABSOLUTE", "|", token.position)
            self._take()
            return {"node": "abs", "operand": value}
        if token.value in {"(", "{"}:
            close = ")" if token.value == "(" else "}"
            value = self._parse_formula()
            if self._peek().value != close:
                raise RestrictedLatexError("LATEX_SUBSET_UNCLOSED_GROUP", close, token.position)
            self._take()
            return value
        raise RestrictedLatexError("LATEX_SUBSET_UNEXPECTED_TOKEN", token.value, token.position)

    def _parse_group(self) -> dict:
        if self._peek().value != "{":
            token = self._peek()
            raise RestrictedLatexError("LATEX_SUBSET_GROUP_REQUIRED", token.value, token.position)
        self._take()
        value = self._parse_formula()
        if self._peek().value != "}":
            token = self._peek()
            raise RestrictedLatexError("LATEX_SUBSET_UNCLOSED_GROUP", token.value, token.position)
        self._take()
        return value

    def _tokenize(self, raw: str) -> list[_Token]:
        tokens: list[_Token] = []
        index = 0
        while index < len(raw):
            if raw[index].isspace():
                index += 1
                continue
            position = index
            if raw[index] == "\\":
                match = re.match(r"\\([A-Za-z]+)", raw[index:])
                if match is None:
                    raise RestrictedLatexError("LATEX_SUBSET_UNKNOWN_COMMAND", raw[index:], index)
                command = match.group(1)
                index += len(match.group(0))
                if command == "frac":
                    tokens.append(_Token("COMMAND", "\\frac", position))
                    continue
                mapped = self._commands.get(command)
                if mapped is None:
                    declared = command if command in self._symbols else f"\\{command}"
                    if declared in self._symbols:
                        tokens.append(_Token("IDENT", declared, position))
                        continue
                    raise RestrictedLatexError(
                        "LATEX_SUBSET_UNKNOWN_COMMAND", f"\\{command}", position
                    )
                if mapped:
                    tokens.append(_Token("OP", mapped, position))
                continue
            if raw[index].isdigit():
                match = re.match(r"\d+", raw[index:])
                assert match is not None
                tokens.append(_Token("NUMBER", match.group(0), position))
                index += len(match.group(0))
                continue
            if raw[index].isalpha() or raw[index] == "_":
                match = re.match(r"[A-Za-z_][A-Za-z0-9_]*", raw[index:])
                assert match is not None
                tokens.append(_Token("IDENT", match.group(0), position))
                index += len(match.group(0))
                continue
            two = raw[index : index + 2]
            if two in {"!=", "<=", ">=", "->"}:
                tokens.append(_Token("OP", two, position))
                index += 2
                continue
            if raw[index] in "+-*/^=<>!(){}|":
                tokens.append(_Token("OP", raw[index], position))
                index += 1
                continue
            raise RestrictedLatexError("LATEX_SUBSET_UNCONSUMED_INPUT", raw[index], position)
        tokens.append(_Token("EOF", "", len(raw)))
        return tokens

    def _peek(self) -> _Token:
        return self._tokens[self._index]

    def _take(self) -> _Token:
        token = self._peek()
        self._index += 1
        return token

    @staticmethod
    def _symbol_mapping(symbols) -> dict[str, str]:
        if symbols is None:
            return {}
        if isinstance(symbols, Mapping):
            result: dict[str, str] = {}
            for surface, value in symbols.items():
                if isinstance(value, str):
                    result[str(surface)] = value
                elif hasattr(value, "symbol_id"):
                    result[str(surface)] = str(value.symbol_id)
                else:
                    raise RestrictedLatexError("LATEX_SUBSET_SYMBOL_TABLE_INVALID", str(surface))
            return result
        result = {}
        for item in symbols:
            if isinstance(item, tuple) and len(item) == 2:
                result[str(item[0])] = str(item[1])
            elif hasattr(item, "surface_name") and hasattr(item, "symbol_id"):
                result[str(item.surface_name)] = str(item.symbol_id)
            else:
                raise RestrictedLatexError("LATEX_SUBSET_SYMBOL_TABLE_INVALID", str(item))
        return result

    @staticmethod
    def _strip_delimiters(raw: str) -> str:
        if raw.startswith("$$") and raw.endswith("$$"):
            return raw[2:-2].strip()
        if raw.startswith("$") and raw.endswith("$"):
            return raw[1:-1].strip()
        if raw.startswith(r"\(") and raw.endswith(r"\)"):
            return raw[2:-2].strip()
        if raw.startswith(r"\[") and raw.endswith(r"\]"):
            return raw[2:-2].strip()
        return raw
