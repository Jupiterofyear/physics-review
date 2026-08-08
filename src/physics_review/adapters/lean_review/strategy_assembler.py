from __future__ import annotations

import re
from typing import Any, Iterable

from physics_review.domain.math_ir import MathIRValidationError

_TACTICS = {"aesop", "ring", "norm_num", "linarith", "field_simp"}
_IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")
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
_TACTIC_LINE = re.compile(
    r"  (?:aesop|ring|norm_num|linarith|field_simp(?: \[[A-Za-z][A-Za-z0-9_]*(?:, [A-Za-z][A-Za-z0-9_]*)*\])?(?: <;> ring)?)\Z"
)


class LeanStrategyAssembler:
    """Turn a closed strategy IR into Lean tactic lines."""

    def emit(
        self,
        strategy: Any | None,
        task: Any | None = None,
        *,
        confirmed_hypotheses: Iterable[str] = (),
    ) -> str | None:
        if strategy is None:
            return None
        if hasattr(strategy, "model_dump"):
            strategy = strategy.model_dump(mode="json", exclude={"schema_version"})
        if not isinstance(strategy, dict) or set(strategy) - {"kind", "tactics"}:
            raise MathIRValidationError("LEAN_EMIT_UNSAFE_IDENTIFIER", "invalid proof strategy IR")
        if strategy.get("kind") != "sequence" or not isinstance(strategy.get("tactics"), list):
            raise MathIRValidationError(
                "LEAN_EMIT_UNSAFE_IDENTIFIER", "strategy must be a tactic sequence"
            )
        known = set(confirmed_hypotheses)
        if task is not None and not known:
            compiled = getattr(task, "compiled", task)
            known.update(
                name for name, _ in getattr(compiled, "hypotheses", ()) if isinstance(name, str)
            )
        lines: list[str] = []
        for index, tactic in enumerate(strategy["tactics"]):
            path = f"$.proof_strategy_ir.tactics[{index}]"
            if not isinstance(tactic, dict) or set(tactic) - {
                "name",
                "hypothesis_refs",
                "on_remaining_goals",
            }:
                raise MathIRValidationError(
                    "LEAN_EMIT_UNSAFE_IDENTIFIER", "invalid tactic node", path
                )
            name = tactic.get("name")
            if name not in _TACTICS:
                raise MathIRValidationError("LEAN_EMIT_UNSAFE_IDENTIFIER", str(name), path)
            refs = tactic.get("hypothesis_refs", [])
            if not isinstance(refs, list) or any(
                not isinstance(ref, str)
                or not _IDENTIFIER.fullmatch(ref)
                or ref in _RESERVED_IDENTIFIERS
                or ref not in known
                for ref in refs
            ):
                raise MathIRValidationError(
                    "LEAN_EMIT_UNSAFE_IDENTIFIER", "unknown hypothesis reference", path
                )
            on_remaining_goals = tactic.get("on_remaining_goals")
            if on_remaining_goals is not None and (
                name != "field_simp" or on_remaining_goals != "ring"
            ):
                raise MathIRValidationError(
                    "LEAN_EMIT_UNSAFE_IDENTIFIER", "unsafe remaining-goals tactic", path
                )
            if name == "field_simp":
                suffix = f" [{', '.join(refs)}]" if refs else ""
                continuation = " <;> ring" if on_remaining_goals == "ring" else ""
                lines.append(f"  field_simp{suffix}{continuation}")
            else:
                lines.append(f"  {name}")
        return "\n".join(lines) if lines else None


def emit_strategy(
    strategy: Any | None,
    task: Any | None = None,
    *,
    confirmed_hypotheses: Iterable[str] = (),
) -> str | None:
    return LeanStrategyAssembler().emit(
        strategy,
        task,
        confirmed_hypotheses=confirmed_hypotheses,
    )


def assemble_source(
    declaration: Any,
    strategy_source: Any | None,
    toolchain: dict[str, Any] | None = None,
) -> str:
    """Assemble fixed imports with already validated declaration/strategy text."""
    if not isinstance(declaration, str):
        declaration = getattr(declaration, "declaration", None) or getattr(
            declaration, "text", None
        )
    if not isinstance(strategy_source, str) and strategy_source is not None:
        strategy_source = getattr(strategy_source, "source", None) or getattr(
            strategy_source, "text", None
        )
    if (
        not isinstance(declaration, str)
        or not declaration
        or "\n" in declaration
        or "\r" in declaration
    ):
        raise MathIRValidationError("LEAN_EMIT_UNSAFE_IDENTIFIER", "unsafe declaration")
    if ":=" in declaration or any(
        token in declaration.lower() for token in ("sorry", "admit", "axiom")
    ):
        raise MathIRValidationError(
            "LEAN_EMIT_UNSAFE_IDENTIFIER", "declaration is not compiler-generated"
        )
    if not isinstance(strategy_source, str) or not strategy_source:
        raise MathIRValidationError("LEAN_EMIT_STRATEGY_REQUIRED", "proof strategy is required")
    if any(token in strategy_source.lower() for token in ("sorry", "admit", "axiom")):
        raise MathIRValidationError(
            "LEAN_EMIT_UNSAFE_IDENTIFIER", "placeholder tactic is forbidden"
        )
    if any(not _TACTIC_LINE.fullmatch(line) for line in strategy_source.splitlines()):
        raise MathIRValidationError(
            "LEAN_EMIT_UNSAFE_IDENTIFIER", "strategy source is not compiler-generated"
        )
    return f"import Mathlib.Tactic\n\n{declaration} := by\n{strategy_source}\n"


__all__ = ["LeanStrategyAssembler", "emit_strategy", "assemble_source"]
