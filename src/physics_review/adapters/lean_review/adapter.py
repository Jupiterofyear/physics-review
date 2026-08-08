import hashlib
import json
import re
import subprocess
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from physics_review.contracts.lean import LeanProofRequest, LeanVerificationResult

CommandRunner = Callable[[list[str], float], subprocess.CompletedProcess[str]]


class LeanMathlibAdapter:
    """Run a manually authored Lean proposition in the pinned Lake project."""

    ADAPTER_VERSION = "0.1.0"
    _FORBIDDEN_TOKENS = re.compile(r"\b(?:sorry|admit)\b", re.IGNORECASE)
    _AXIOM_DECLARATION = re.compile(r"\baxiom\s+([A-Za-z_][A-Za-z0-9_']*)")

    def __init__(
        self,
        project_dir: str | Path = "lean_review",
        *,
        audit_dir: str | Path | None = None,
        lake_command: str = "lake",
        command_runner: CommandRunner | None = None,
        timeout_seconds: float = 60,
    ) -> None:
        self._project_dir = Path(project_dir).resolve()
        self._audit_dir = Path(audit_dir).resolve() if audit_dir else self._project_dir / "audits"
        self._lake_command = lake_command
        self._is_contract_runner = command_runner is not None
        self._command_runner = command_runner or self._run_command
        self._timeout_seconds = timeout_seconds

    def verify(self, request: LeanProofRequest) -> LeanVerificationResult:
        digest = hashlib.sha256(request.lean_source.encode("utf-8")).hexdigest()[:16]
        safe_id = (
            re.sub(r"[^A-Za-z0-9_]+", "_", request.proposition_id).strip("_")[:80] or "proposition"
        )
        input_path = self._audit_dir / "sources" / f"{safe_id}_{digest}.lean"
        created_at = datetime.now(timezone.utc)
        versions = self._versions()
        input_path.parent.mkdir(parents=True, exist_ok=True)
        input_path.write_text(request.lean_source, encoding="utf-8", newline="\n")
        rejection = self._static_rejection(request)
        if rejection is not None:
            result = self._result(
                request,
                result="error",
                conclusion="rejected",
                input_path=input_path,
                compile_log=rejection,
                return_code=2,
                created_at=created_at,
                versions=versions,
            )
            return self._save_audit(result, request)

        try:
            self._ensure_project()
            completed = self._command_runner(
                [self._lake_command, "env", "lean", str(input_path)], self._timeout_seconds
            )
            log = (completed.stdout or "") + (completed.stderr or "")
            return_code = int(completed.returncode)
            if self._is_contract_runner:
                result = self._result(
                    request,
                    result="unknown",
                    conclusion="build-failed",
                    input_path=input_path,
                    compile_log="LEAN_CONTRACT_RUNNER: injected command runners cannot prove Lean claims\n"
                    + log,
                    return_code=125,
                    created_at=created_at,
                    versions=versions,
                )
            elif return_code == 0 and not self._FORBIDDEN_TOKENS.search(log):
                result = self._result(
                    request,
                    result="proved",
                    conclusion="gamma-entails-c",
                    input_path=input_path,
                    compile_log=log,
                    return_code=return_code,
                    created_at=created_at,
                    versions=versions,
                )
            else:
                result = self._result(
                    request,
                    result="error",
                    conclusion="build-failed",
                    input_path=input_path,
                    compile_log=log or "LEAN_BUILD_FAILED",
                    return_code=return_code or 2,
                    created_at=created_at,
                    versions=versions,
                )
        except subprocess.TimeoutExpired as exc:
            log = f"LEAN_TIMEOUT: {exc}"
            result = self._result(
                request,
                result="unknown",
                conclusion="build-failed",
                input_path=input_path,
                compile_log=log,
                return_code=124,
                created_at=created_at,
                versions=versions,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            result = self._result(
                request,
                result="error",
                conclusion="build-failed",
                input_path=input_path,
                compile_log=f"LEAN_UNAVAILABLE: {exc}",
                return_code=127,
                created_at=created_at,
                versions=versions,
            )
        return self._save_audit(result, request)

    def _ensure_project(self) -> None:
        if not self._project_dir.is_dir():
            raise FileNotFoundError(f"LEAN_PROJECT_MISSING: {self._project_dir}")
        for name in ("lakefile.toml", "lean-toolchain", "lake-manifest.json"):
            if not (self._project_dir / name).is_file():
                raise FileNotFoundError(f"LEAN_PROJECT_FILE_MISSING: {name}")

    def _versions(self) -> tuple[str, str, str]:
        try:
            lean = (self._project_dir / "lean-toolchain").read_text(encoding="utf-8").strip()
            manifest = json.loads(
                (self._project_dir / "lake-manifest.json").read_text(encoding="utf-8")
            )
            mathlib = "unknown"
            for package in manifest.get("packages", []):
                if package.get("name") == "mathlib":
                    source = package.get("source", {})
                    git = source.get("git", {})
                    mathlib = str(git.get("rev", source.get("rev", package.get("rev", "unknown"))))
                    break
            lakefile = (self._project_dir / "lakefile.toml").read_text(encoding="utf-8")
            match = re.search(r"version\s*=\s*['\"]([^'\"]+)", lakefile)
            project = match.group(1) if match else "unknown"
            return lean or "unknown", mathlib, project
        except (OSError, json.JSONDecodeError, TypeError):
            return "unknown", "unknown", "unknown"

    def _static_rejection(self, request: LeanProofRequest) -> str | None:
        if not request.natural_language_confirmed:
            return "LEAN_NATURAL_LANGUAGE_CONFIRMATION_REQUIRED"
        if self._FORBIDDEN_TOKENS.search(request.lean_source):
            return "LEAN_FORBIDDEN_PLACEHOLDER: sorry/admit is not permitted"
        undeclared = sorted(
            set(self._AXIOM_DECLARATION.findall(request.lean_source)) - set(request.allowed_axioms)
        )
        if undeclared:
            return "LEAN_UNAPPROVED_AXIOM: " + ", ".join(undeclared)
        return None

    def _run_command(self, args: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            args,
            cwd=self._project_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )

    def _result(
        self,
        request: LeanProofRequest,
        *,
        result: Literal["proved", "unknown", "error"],
        conclusion: Literal["gamma-entails-c", "rejected", "build-failed"],
        input_path: Path,
        compile_log: str,
        return_code: int,
        created_at: datetime,
        versions: tuple[str, str, str],
    ) -> LeanVerificationResult:
        return LeanVerificationResult(
            document_id=request.document_id,
            proposition_id=request.proposition_id,
            result=result,
            conclusion=conclusion,
            natural_language_confirmed=request.natural_language_confirmed,
            promotable_to_review=False,
            lean_version=versions[0],
            mathlib_version=versions[1],
            project_version=versions[2],
            input_file=str(input_path),
            compile_log=compile_log,
            return_code=return_code,
            created_at=created_at,
        )

    def _save_audit(
        self, result: LeanVerificationResult, request: LeanProofRequest
    ) -> LeanVerificationResult:
        self._audit_dir.mkdir(parents=True, exist_ok=True)
        safe_id = re.sub(r"[^A-Za-z0-9_]+", "_", request.proposition_id).strip("_") or "proposition"
        audit_path = (
            self._audit_dir / f"{safe_id}-{result.created_at.strftime('%Y%m%dT%H%M%SZ')}.json"
        )
        payload = {
            "request": request.model_dump(mode="json"),
            "result": result.model_dump(mode="json"),
            "adapter_version": self.ADAPTER_VERSION,
        }
        audit_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
        )
        return result.model_copy(update={"audit_file": str(audit_path)})
