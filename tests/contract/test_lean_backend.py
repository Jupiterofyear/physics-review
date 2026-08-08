import hashlib
import json
import subprocess
from pathlib import Path

from physics_review.adapters.lean_review import LeanMathlibAdapter
from physics_review.adapters.lean_review.task_runner import LeanTaskRunner
from physics_review.contracts.lean import LeanProofRequest
from physics_review.contracts.proof import ProofTask


def request(source: str, *, confirmed: bool = True) -> LeanProofRequest:
    return LeanProofRequest(
        document_id="DOC-LEAN",
        proposition_id="P-1",
        natural_language_statement="For every natural number n, n + 0 = n.",
        natural_language_confirmed=confirmed,
        lean_source=source,
        source_refs=["EQ-1"],
    )


def project(tmp_path: Path) -> Path:
    root = tmp_path / "lean_review"
    root.mkdir()
    (root / "lakefile.toml").write_text(
        'name = "lean_review"\nversion = "0.1.0"\n', encoding="utf-8"
    )
    (root / "lean-toolchain").write_text("v4.19.0\n", encoding="utf-8")
    (root / "lake-manifest.json").write_text(
        json.dumps(
            {
                "version": 7,
                "packages": [{"name": "mathlib", "source": {"git": {"rev": "fixed-rev"}}}],
            }
        ),
        encoding="utf-8",
    )
    return root


def test_lean_adapter_injected_runner_is_a_contract_test_not_a_proof(tmp_path: Path) -> None:
    root = project(tmp_path)

    def runner(args: list[str], timeout: float):
        assert args[:3] == ["lake", "env", "lean"]
        return subprocess.CompletedProcess(args, 0, stdout="Build completed\n", stderr="")

    result = LeanMathlibAdapter(root, command_runner=runner).verify(
        request("import Mathlib\ntheorem demo (n : Nat) : n + 0 = n := by exact Nat.add_zero n")
    )

    assert result.result == "unknown"
    assert result.conclusion == "build-failed"
    assert result.promotable_to_review is False
    assert result.return_code == 125
    assert "LEAN_CONTRACT_RUNNER" in result.compile_log
    assert result.lean_version == "v4.19.0"
    assert result.mathlib_version == "fixed-rev"
    assert Path(result.input_file).is_file()
    assert Path(result.audit_file).is_file()


def test_lean_rejects_sorry_and_missing_natural_language_confirmation(tmp_path: Path) -> None:
    root = project(tmp_path)
    adapter = LeanMathlibAdapter(root)
    sorry = adapter.verify(request("theorem demo : True := by sorry"))
    unconfirmed = adapter.verify(request("theorem demo : True := by trivial", confirmed=False))

    assert sorry.conclusion == "rejected"
    assert "LEAN_FORBIDDEN_PLACEHOLDER" in sorry.compile_log
    assert unconfirmed.conclusion == "rejected"
    assert "LEAN_NATURAL_LANGUAGE_CONFIRMATION_REQUIRED" in unconfirmed.compile_log


def test_lean_adapter_injected_failure_is_not_a_proof(tmp_path: Path) -> None:
    root = project(tmp_path)

    def runner(args: list[str], timeout: float):
        return subprocess.CompletedProcess(args, 1, stdout="", stderr="type mismatch")

    result = LeanMathlibAdapter(root, command_runner=runner).verify(
        request("theorem demo : True := by trivial")
    )

    assert result.result == "unknown"
    assert result.conclusion == "build-failed"
    assert result.return_code == 125
    assert "LEAN_CONTRACT_RUNNER" in result.compile_log
    assert "type mismatch" in result.compile_log


def test_task_runner_injected_runner_is_a_contract_test_not_a_proof(tmp_path: Path) -> None:
    root = project(tmp_path)
    source = "import Mathlib\n\ntheorem demo : True := by trivial\n"
    task = ProofTask(
        proof_task_id="TASK-1",
        document_id="DOC-1",
        formalization_version_id="FORM-1",
        proposition_id="PROP-1",
        theorem_name="demo",
        theorem_statement="True",
        generated_source=source,
        generated_source_sha256=hashlib.sha256(source.encode("utf-8")).hexdigest(),
        task_kind="linear",
    )

    def runner(args: list[str], timeout: float):
        assert args[:3] == ["lake", "env", "lean"]
        assert "audits" in args[3]
        return subprocess.CompletedProcess(args, 0, stdout="Build completed\n", stderr="")

    evidence = LeanTaskRunner(root, command_runner=runner).run(task)
    assert evidence.status == "unsupported"
    assert evidence.exit_code == 125
    assert evidence.runner == "lean-lake-contract/2.1"
    assert "LEAN_CONTRACT_RUNNER" in evidence.stdout
    assert not list((root / "LeanReview").glob("Generated_*.lean"))
