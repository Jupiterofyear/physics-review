import hashlib
import json
import subprocess
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sympy import Symbol
from sympy.parsing.sympy_parser import parse_expr, standard_transformations
from sympy.printing.mathematica import mathematica_code

from physics_review.contracts.math import ParseDiagnostic
from physics_review.contracts.review import BackendEvidence, BackendIdentity, BackendResult
from physics_review.contracts.verification import MathObligation, ObligationKind


class WolframScriptMathBackend:
    def __init__(
        self,
        *,
        executable: str | Path = "wolframscript",
        version: str | None = None,
        adapter_version: str = "0.1.0",
        command_runner: Callable[[list[str], float], Any] | None = None,
    ) -> None:
        self._executable = str(executable)
        self._version = version or "unknown"
        self._adapter_version = adapter_version
        self._command_runner = command_runner
        self._identity = BackendIdentity(
            name="wolframscript",
            version=self._version,
            adapter_version=adapter_version,
        )

    @property
    def identity(self) -> BackendIdentity:
        return self._identity

    def verify(self, obligation: MathObligation) -> BackendEvidence:
        started = time.perf_counter()
        deadline = started + obligation.timeout_seconds
        version_budget = max(1, min(int(obligation.timeout_seconds / 2), 5))
        version_diagnostic = self._discover_version(version_budget)
        normalized_input = self._normalized_input(obligation)
        diagnostics = list(version_diagnostic)
        raw_output = ""
        result = BackendResult.error
        try:
            code = self._build_code(obligation)
        except Exception as exc:
            diagnostics.append(
                ParseDiagnostic(
                    code="WOLFRAM_TRANSLATION_ERROR",
                    message=str(exc),
                    severity="error",
                )
            )
            return self._evidence(
                obligation,
                normalized_input,
                result,
                raw_output,
                diagnostics,
                started,
            )
        try:
            completed = self._run(
                [self._executable, "-code", code],
                max(0.1, deadline - time.perf_counter()),
            )
            raw_output = self._raw_output(completed)
            if completed.returncode != 0:
                diagnostics.append(
                    ParseDiagnostic(
                        code="WOLFRAM_PROCESS_ERROR",
                        message=(
                            completed.stderr or "wolframscript returned a non-zero exit code"
                        ).strip(),
                        severity="error",
                    )
                )
            else:
                result = self._parse_result(completed.stdout)
        except subprocess.TimeoutExpired as exc:
            raw_output = self._timeout_output(exc)
            result = BackendResult.timeout
            diagnostics.append(
                ParseDiagnostic(
                    code="WOLFRAM_TIMEOUT",
                    message=f"wolframscript exceeded {obligation.timeout_seconds} seconds",
                    severity="error",
                )
            )
        except FileNotFoundError as exc:
            raw_output = str(exc)
            diagnostics.append(
                ParseDiagnostic(
                    code="WOLFRAM_UNAVAILABLE",
                    message=f"wolframscript executable was not found: {self._executable}",
                    severity="error",
                )
            )
        except Exception as exc:
            raw_output = str(exc)
            diagnostics.append(
                ParseDiagnostic(code="WOLFRAM_BACKEND_ERROR", message=str(exc), severity="error")
            )
        return self._evidence(
            obligation,
            normalized_input,
            result,
            raw_output,
            diagnostics,
            started,
        )

    def _discover_version(self, timeout_seconds: int) -> list[ParseDiagnostic]:
        if self._version != "unknown":
            return []
        try:
            completed = self._run(
                [self._executable, "-code", "$Version"],
                float(min(timeout_seconds, 5)),
            )
        except FileNotFoundError:
            self._set_version("unavailable")
            return [
                ParseDiagnostic(
                    code="WOLFRAM_VERSION_UNAVAILABLE",
                    message=f"wolframscript executable was not found: {self._executable}",
                    severity="warning",
                )
            ]
        except subprocess.TimeoutExpired:
            self._set_version("unknown")
            return [
                ParseDiagnostic(
                    code="WOLFRAM_VERSION_TIMEOUT",
                    message="could not obtain the Wolfram kernel version before the timeout",
                    severity="warning",
                )
            ]
        version_output = self._text(completed.stdout).strip()
        if completed.returncode != 0 or not version_output:
            self._set_version("unknown")
            return [
                ParseDiagnostic(
                    code="WOLFRAM_VERSION_UNKNOWN",
                    message=(
                        self._text(completed.stderr)
                        or "could not obtain the Wolfram kernel version"
                    ).strip(),
                    severity="warning",
                )
            ]
        self._set_version(version_output.strip('"'))
        return []

    def _set_version(self, version: str) -> None:
        self._version = version or "unknown"
        self._identity = BackendIdentity(
            name="wolframscript",
            version=self._version,
            adapter_version=self._adapter_version,
        )

    def _run(self, args: list[str], timeout: float) -> Any:
        if self._command_runner is not None:
            return self._command_runner(args, timeout)
        return subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def _build_code(self, obligation: MathObligation) -> str:
        local = {item.name: Symbol(item.name) for item in obligation.symbol_declarations}
        conclusion = self._to_wolfram(obligation.conclusion_expression, local)
        premises = [self._to_wolfram(item, local) for item in obligation.premise_expressions]
        assumptions = [self._to_wolfram(item, local) for item in obligation.assumption_expressions]
        if obligation.kind == ObligationKind.implication:
            target = f"Implies[{self._and(premises)}, {conclusion}]"
        elif (
            obligation.kind
            in {
                ObligationKind.equality,
                ObligationKind.substitution,
                ObligationKind.derivative,
                ObligationKind.antiderivative,
            }
            and "==" not in conclusion
        ):
            target = f"(({conclusion}) == 0)"
        else:
            target = conclusion
        assumption = self._and(assumptions)
        return (
            f"value = Quiet@Check[FullSimplify[{target}, Assumptions -> {assumption}], $Failed];\n"
            'classification = Which[TrueQ[value], "proved", TrueQ[Not[value]], "disproved", True, "unknown"];\n'
            'Print[ExportString[<|"result" -> classification, "value" -> ToString[value, InputForm], '
            '"kernel_version" -> $Version|>, "JSON"]];'
        )

    @staticmethod
    def _to_wolfram(expression: str, local: dict[str, Symbol]) -> str:
        parsed = parse_expr(
            expression,
            local_dict=local,
            transformations=standard_transformations,
            evaluate=False,
        )
        return mathematica_code(parsed)

    @staticmethod
    def _and(expressions: list[str]) -> str:
        if not expressions:
            return "True"
        return expressions[0] if len(expressions) == 1 else f"And[{', '.join(expressions)}]"

    @staticmethod
    def _parse_result(stdout: str) -> BackendResult:
        for line in reversed([item.strip() for item in stdout.splitlines() if item.strip()]):
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            value = payload.get("result") if isinstance(payload, dict) else None
            if value == BackendResult.proved.value:
                return BackendResult.proved
            if value == BackendResult.disproved.value:
                return BackendResult.disproved
            if value == BackendResult.unknown.value:
                return BackendResult.unknown
        raise ValueError("WOLFRAM_INVALID_OUTPUT: no valid JSON result was returned")

    @staticmethod
    def _raw_output(completed: Any) -> str:
        stdout = WolframScriptMathBackend._text(completed.stdout)
        stderr = WolframScriptMathBackend._text(completed.stderr)
        return stdout if not stderr else f"{stdout}\n[stderr]\n{stderr}"

    @staticmethod
    def _timeout_output(exc: subprocess.TimeoutExpired) -> str:
        output = WolframScriptMathBackend._text(exc.output)
        error = WolframScriptMathBackend._text(exc.stderr)
        return output if not error else f"{output}\n[stderr]\n{error}"

    @staticmethod
    def _text(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, bytes):
            return value.decode("utf-8", errors="replace")
        return str(value)

    def _evidence(
        self,
        obligation: MathObligation,
        normalized_input: str,
        result: BackendResult,
        raw_output: str,
        diagnostics: list[ParseDiagnostic],
        started: float,
    ) -> BackendEvidence:
        evidence_key = f"{obligation.id}\n{self.identity.model_dump_json()}\n{normalized_input}"
        evidence_id = f"EVID-{hashlib.sha256(evidence_key.encode()).hexdigest()[:24]}"
        raw_output_ref = (
            f"sha256:{hashlib.sha256(raw_output.encode('utf-8')).hexdigest()}"
            if raw_output
            else None
        )
        return BackendEvidence(
            id=evidence_id,
            obligation_id=obligation.id,
            document_id=obligation.document_id,
            backend=self.identity,
            result=result,
            normalized_input=normalized_input,
            raw_output_ref=raw_output_ref,
            raw_output=raw_output or None,
            source_refs=list(obligation.source_refs),
            diagnostics=diagnostics,
            duration_ms=max(0, int((time.perf_counter() - started) * 1000)),
            created_at=datetime.now(timezone.utc),
        )

    @staticmethod
    def _normalized_input(obligation: MathObligation) -> str:
        return "\n".join(
            (
                f"kind={obligation.kind.value}",
                f"premises={obligation.premise_expressions}",
                f"assumptions={obligation.assumption_expressions}",
                f"conclusion={obligation.conclusion_expression}",
            )
        )
