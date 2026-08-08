from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from physics_review.domain.math_ir import CompiledProposition, MathIRValidationError

_IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")
_TYPE = re.compile(
    r"(?:Nat|Int|Rat|Real|Complex|\([A-Za-z][A-Za-z0-9_]*(?: -> [A-Za-z][A-Za-z0-9_]*)+\))\Z"
)
_RESERVED_IDENTIFIERS = {
    "abbrev",
    "axiom",
    "by",
    "class",
    "def",
    "do",
    "else",
    "end",
    "example",
    "export",
    "extends",
    "fun",
    "if",
    "import",
    "in",
    "inductive",
    "instance",
    "let",
    "macro",
    "match",
    "namespace",
    "opaque",
    "open",
    "section",
    "structure",
    "syntax",
    "theorem",
    "then",
    "variable",
    "where",
    "with",
    "Complex",
    "False",
    "Int",
    "Nat",
    "Prop",
    "Rat",
    "Real",
    "True",
    "Type",
}


@dataclass(frozen=True)
class LeanDeclaration:
    theorem_name: str
    declaration: str
    statement: str


class LeanDeclarationEmitter:
    """Emit only compiler-produced binders and expressions into a theorem declaration."""

    def emit(
        self,
        theorem_name: str | Any,
        compiled: CompiledProposition | None = None,
    ) -> LeanDeclaration:
        """Emit a declaration from a name/compiled pair or a task spec.

        The public application contract passes a ``ProofTaskSpec``.  The
        compiler's internal path passes the already allocated theorem name
        and compiled proposition separately.  Supporting both keeps theorem
        naming in the application layer while preserving a small emitter API.
        """
        if compiled is None and not isinstance(theorem_name, str):
            task = theorem_name
            compiled = getattr(task, "compiled", None)
            if not isinstance(compiled, CompiledProposition):
                raise MathIRValidationError(
                    "LEAN_EMIT_COMPILED_PROPOSITION_REQUIRED",
                    "task spec must contain a compiled proposition",
                )
            theorem_name = getattr(task, "theorem_name", None) or self._default_theorem_name(task)
        if not isinstance(theorem_name, str) or not isinstance(compiled, CompiledProposition):
            raise MathIRValidationError(
                "LEAN_EMIT_COMPILED_PROPOSITION_REQUIRED",
                "a theorem name and compiled proposition are required",
            )
        self._check_identifier(theorem_name)
        binder_parts: list[str] = []
        names: set[str] = set()
        for name, type_name, _ in compiled.binders:
            self._check_identifier(name)
            if name in names:
                raise MathIRValidationError(
                    "LEAN_EMIT_UNSAFE_IDENTIFIER", f"duplicate binder {name}"
                )
            names.add(name)
            self._check_type(type_name)
            binder_parts.append(f"({name} : {type_name})")
        for name, text in compiled.hypotheses:
            self._check_identifier(name)
            if name in names:
                raise MathIRValidationError(
                    "LEAN_EMIT_UNSAFE_IDENTIFIER", f"duplicate hypothesis {name}"
                )
            names.add(name)
            if not text or any(token in text for token in ("\n", "\r", ";", "--", "/-", "-/", "`")):
                raise MathIRValidationError("LEAN_EMIT_UNSAFE_IDENTIFIER", "unsafe hypothesis text")
            binder_parts.append(f"({name} : {text})")
        prefix = " ".join(binder_parts)
        if not compiled.goal or any(
            token in compiled.goal for token in ("\n", "\r", ";", "--", "/-", "-/", "`")
        ):
            raise MathIRValidationError("LEAN_EMIT_UNSAFE_IDENTIFIER", "unsafe theorem goal")
        statement = f"{prefix} : {compiled.goal}" if prefix else compiled.goal
        declaration = (
            f"theorem {theorem_name} {statement}"
            if prefix
            else f"theorem {theorem_name} : {statement}"
        )
        return LeanDeclaration(theorem_name, declaration, statement)

    @staticmethod
    def _check_identifier(value: str) -> None:
        if (
            not isinstance(value, str)
            or not _IDENTIFIER.fullmatch(value)
            or value in _RESERVED_IDENTIFIERS
        ):
            raise MathIRValidationError("LEAN_EMIT_UNSAFE_IDENTIFIER", str(value))

    @staticmethod
    def _check_type(value: str) -> None:
        if not isinstance(value, str) or not _TYPE.fullmatch(value):
            raise MathIRValidationError("LEAN_EMIT_UNSAFE_IDENTIFIER", str(value))

    @staticmethod
    def _default_theorem_name(task: Any) -> str:
        proposition_id = str(getattr(task, "proposition_id", "task"))
        suffix = str(getattr(task, "suffix", "main"))
        value = re.sub(r"[^A-Za-z0-9_]+", "_", f"{proposition_id}_{suffix}").strip("_")
        return "formalized_" + (value[:100] or "task")


def emit_declaration(
    theorem_name: str | Any,
    compiled: CompiledProposition | None = None,
) -> LeanDeclaration:
    return LeanDeclarationEmitter().emit(theorem_name, compiled)


__all__ = ["LeanDeclaration", "LeanDeclarationEmitter", "emit_declaration"]
