import hashlib
import json
import re
import subprocess
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from physics_review.contracts.proof import ProofEvidence, ProofTask

CommandRunner = Callable[[list[str], float], subprocess.CompletedProcess[str]]


class LeanTaskRunner:
    ADAPTER_VERSION = "2.1"
    _FORBIDDEN = re.compile(r"\b(?:sorry|admit)\b", re.IGNORECASE)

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

    def run(self, task: ProofTask) -> ProofEvidence:
        created_at = datetime.now(timezone.utc)
        started = time.perf_counter()
        source_hash = hashlib.sha256(task.generated_source.encode("utf-8")).hexdigest()
        if source_hash != task.generated_source_sha256:
            return self._evidence(
                task, "failed", 2, "PROOF_SOURCE_HASH_MISMATCH", "", created_at, started
            )
        if task.theorem_declaration is not None:
            declaration_hash = hashlib.sha256(task.theorem_declaration.encode("utf-8")).hexdigest()
            if task.theorem_declaration_sha256 != declaration_hash:
                return self._evidence(
                    task,
                    "failed",
                    2,
                    "PROOF_DECLARATION_HASH_MISMATCH",
                    "",
                    created_at,
                    started,
                )
            if task.theorem_declaration not in task.generated_source:
                return self._evidence(
                    task,
                    "failed",
                    2,
                    "PROOF_DECLARATION_NOT_IN_SOURCE",
                    "",
                    created_at,
                    started,
                )
        rejection = self._static_rejection(task)
        if rejection is not None:
            return self._evidence(task, "failed", 2, rejection, "", created_at, started)
        versions = self._versions()
        if not self._project_available():
            return self._evidence(
                task,
                "unsupported",
                127,
                "LEAN_UNAVAILABLE: pinned Lake project is not available",
                "",
                created_at,
                started,
                versions=versions,
            )
        safe_name = re.sub(r"[^A-Za-z0-9_]+", "_", task.theorem_name).strip("_")[:100]
        source_hash_short = task.generated_source_sha256[:16]
        input_path = self._audit_dir / "proof-tasks" / f"{safe_name}-{source_hash_short}.lean"
        input_path.parent.mkdir(parents=True, exist_ok=True)
        input_path.write_text(task.generated_source, encoding="utf-8", newline="\n")
        try:
            if self._is_contract_runner:
                completed = self._command_runner(
                    [self._lake_command, "env", "lean", str(input_path)],
                    self._timeout_seconds,
                )
                stdout = completed.stdout or ""
                stderr = completed.stderr or ""
                return self._evidence(
                    task,
                    "unsupported",
                    125,
                    "LEAN_CONTRACT_RUNNER: injected command runners cannot create proof evidence\n"
                    + stdout,
                    stderr,
                    created_at,
                    started,
                    versions=versions,
                    runner="lean-lake-contract/2.1",
                )
            toolchain_output, actual_lean_version = self._real_toolchain_evidence()
            versions = (actual_lean_version, versions[1], versions[2])
            completed = self._command_runner(
                [self._lake_command, "env", "lean", str(input_path)],
                self._timeout_seconds,
            )
            stdout = toolchain_output + "\n" + (completed.stdout or "")
            stderr = completed.stderr or ""
            status: Literal["proved", "failed"] = (
                "proved" if completed.returncode == 0 else "failed"
            )
            return self._evidence(
                task,
                status,
                int(completed.returncode),
                stdout,
                stderr,
                created_at,
                started,
                versions=versions,
            )
        except subprocess.TimeoutExpired as exc:
            return self._evidence(
                task,
                "timeout",
                124,
                f"LEAN_TIMEOUT: {exc}",
                "",
                created_at,
                started,
                versions=versions,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return self._evidence(
                task,
                "unsupported",
                127,
                f"LEAN_UNAVAILABLE: {exc}",
                "",
                created_at,
                started,
                versions=versions,
            )

    def _static_rejection(self, task: ProofTask) -> str | None:
        if self._FORBIDDEN.search(task.generated_source):
            return "LEAN_FORBIDDEN_PLACEHOLDER: sorry/admit is not permitted"
        if re.search(r"\baxiom\s+", task.generated_source, re.IGNORECASE):
            return "LEAN_UNAPPROVED_AXIOM: generated source may not declare axioms"
        return None

    def _project_available(self) -> bool:
        return self._project_dir.is_dir() and all(
            (self._project_dir / name).is_file()
            for name in ("lakefile.toml", "lean-toolchain", "lake-manifest.json")
        )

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
            return lean or "unknown", mathlib, match.group(1) if match else "unknown"
        except (OSError, json.JSONDecodeError, TypeError):
            return "unknown", "unknown", "unknown"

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

    def _real_toolchain_evidence(self) -> tuple[str, str]:
        lake_version = subprocess.run(
            [self._lake_command, "--version"],
            cwd=self._project_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=self._timeout_seconds,
            check=False,
        )
        lean_version = subprocess.run(
            [self._lake_command, "env", "lean", "--version"],
            cwd=self._project_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=self._timeout_seconds,
            check=False,
        )
        output = (
            "TOOLCHAIN_EVIDENCE\n"
            f"lake --version (exit {lake_version.returncode}):\n"
            f"{lake_version.stdout or ''}{lake_version.stderr or ''}\n"
            f"lake env lean --version (exit {lean_version.returncode}):\n"
            f"{lean_version.stdout or ''}{lean_version.stderr or ''}"
        )
        if lake_version.returncode != 0 or lean_version.returncode != 0:
            raise OSError("LEAN_TOOLCHAIN_VERSION_CHECK_FAILED: " + output)
        match = re.search(r"Lean \(version ([^)]+)\)", lean_version.stdout or "")
        if match is None:
            raise OSError("LEAN_TOOLCHAIN_VERSION_UNRECOGNIZED: " + output)
        return output, "Lean (version " + match.group(1) + ")"

    def _evidence(
        self,
        task: ProofTask,
        status: Literal["proved", "failed", "timeout", "unsupported", "stale", "not-reviewed"],
        exit_code: int,
        stdout: str,
        stderr: str,
        created_at: datetime,
        started: float,
        *,
        versions: tuple[str, str, str] = ("unavailable", "unavailable", "unavailable"),
        runner: str | None = None,
    ) -> ProofEvidence:
        evidence_seed = (
            f"{task.proof_task_id}:{task.generated_source_sha256}:{created_at.isoformat()}"
        )
        evidence_id = "EVID-" + hashlib.sha256(evidence_seed.encode("utf-8")).hexdigest()
        return ProofEvidence(
            proof_evidence_id=evidence_id,
            proof_task_id=task.proof_task_id,
            document_id=task.document_id,
            formalization_version_id=task.formalization_version_id,
            proposition_id=task.proposition_id,
            generated_source_sha256=task.generated_source_sha256,
            runner=runner or f"lean-lake/{self.ADAPTER_VERSION}-real",
            lean_version=versions[0],
            mathlib_version=versions[1],
            project_version=versions[2],
            status=status,
            exit_code=exit_code,
            stdout_ref="sha256:" + hashlib.sha256(stdout.encode("utf-8")).hexdigest(),
            stderr_ref="sha256:" + hashlib.sha256(stderr.encode("utf-8")).hexdigest(),
            stdout=stdout,
            stderr=stderr,
            duration_ms=max(0, int((time.perf_counter() - started) * 1000)),
            created_at=created_at,
        )
