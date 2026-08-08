import argparse
import base64
import hashlib
import json
import sys
from datetime import datetime, timezone
from importlib import resources
from pathlib import Path

from physics_review.adapters.lean_review import LeanMathlibAdapter
from physics_review.application.build_review import BuildReview
from physics_review.application.generate_candidates import GenerateCandidates
from physics_review.application.generate_report import GenerateReport
from physics_review.application.import_document import ImportDocument
from physics_review.application.record_decision import RecordDecision
from physics_review.bootstrap import Runtime, create_runtime
from physics_review.contracts.document import DocumentSource
from physics_review.contracts.formalization import (
    FormalizationCandidateSet,
    HumanSemanticDecision,
    SemanticDecisionInput,
)
from physics_review.contracts.lean import LeanProofRequest
from physics_review.contracts.reporting import ReportOptions
from physics_review.contracts.review import CandidateRequest, DecisionRequest, ReviewGraphAggregate
from physics_review.domain.candidate_validation import FormalizationCandidateValidator


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="physics-review")
    parser.add_argument("--database", default="physics_review.db")
    subparsers = parser.add_subparsers(dest="command", required=True)

    import_parser = subparsers.add_parser("import")
    import_parser.add_argument("path", type=Path)

    inspect_parser = subparsers.add_parser("inspect")
    inspect_parser.add_argument("document_id")

    verify_parser = subparsers.add_parser("verify")
    verify_parser.add_argument("document_id")

    report_parser = subparsers.add_parser("report")
    report_parser.add_argument("document_id")
    report_parser.add_argument("--output", type=Path, default=Path("review-output"))

    build_parser = subparsers.add_parser("build-review")
    build_parser.add_argument("document_id")
    build_parser.add_argument("--input", type=Path, required=True)

    recalculate_parser = subparsers.add_parser("recalculate")
    recalculate_parser.add_argument("document_id")
    recalculate_parser.add_argument("--changed", nargs="*", default=[])

    decide_parser = subparsers.add_parser("decide")
    decide_parser.add_argument("document_id")
    decide_parser.add_argument("--input", type=Path, required=True)

    candidates_parser = subparsers.add_parser("generate-candidates")
    candidates_parser.add_argument("document_id")
    candidates_parser.add_argument("--input", type=Path, required=True)

    serve_parser = subparsers.add_parser("serve")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8000)

    lean_parser = subparsers.add_parser("lean-verify")
    lean_parser.add_argument("document_id")
    lean_parser.add_argument("--input", type=Path, required=True)

    formalize_parser = subparsers.add_parser("formalize")
    formalize_parser.add_argument("document_id")
    formalize_parser.add_argument("--prompt-version", default="formalization-v2")
    formalize_parser.add_argument("--input", type=Path)

    queue_parser = subparsers.add_parser("review-queue")
    queue_parser.add_argument("document_id")

    semantic_parser = subparsers.add_parser("decide-formalization")
    semantic_parser.add_argument("document_id")
    semantic_parser.add_argument("--input", type=Path, required=True)

    confirm_parser = subparsers.add_parser("confirm")
    confirm_parser.add_argument("document_id")

    prove_parser = subparsers.add_parser("prove")
    prove_parser.add_argument("document_id")

    render_parser = subparsers.add_parser("render")
    render_parser.add_argument("document_id")
    render_parser.add_argument("--output", type=Path, required=True)
    return parser


def run(args: argparse.Namespace, runtime: Runtime) -> dict:
    if args.command == "import":
        return _import(args.path, runtime)
    if args.command == "inspect":
        return _inspect(args.document_id, runtime)
    if args.command == "verify":
        return _verify(args.document_id, runtime)
    if args.command == "report":
        return _report(args.document_id, args.output, runtime)
    if args.command == "serve":
        return _serve(args.host, args.port, runtime)
    if args.command == "lean-verify":
        return _lean_verify(args.document_id, args.input, runtime)
    if args.command == "formalize":
        return _formalize(args.document_id, args.prompt_version, args.input, runtime)
    if args.command == "review-queue":
        return _review_queue(args.document_id, runtime)
    if args.command == "decide-formalization":
        return _decide_formalization(args.document_id, args.input, runtime)
    if args.command == "confirm":
        return _confirm(args.document_id, runtime)
    if args.command == "prove":
        return _prove(args.document_id, runtime)
    if args.command == "render":
        return _render_annotated(args.document_id, args.output, runtime)
    if args.command == "build-review":
        return _build_review(args.document_id, args.input, runtime)
    if args.command == "recalculate":
        return _recalculate(args.document_id, args.changed, runtime)
    if args.command == "decide":
        return _decide(args.document_id, args.input, runtime)
    if args.command == "generate-candidates":
        return _generate_candidates(args.document_id, args.input, runtime)
    raise ValueError(f"unknown command: {args.command}")


def _import(path: Path, runtime: Runtime) -> dict:
    content = path.read_bytes()
    aggregate = ImportDocument(
        reader=runtime.reader,
        block_parser=runtime.block_parser,
        formula_extractor=runtime.formula_scanner,
        repository=runtime.repository,
    ).execute(
        DocumentSource(
            source_name=path.name,
            content_base64=base64.b64encode(content).decode("ascii"),
        )
    )
    return {
        "document_id": aggregate.document.id,
        "source_name": aggregate.document.source_name,
        "byte_sha256": aggregate.document.byte_sha256,
        "text_sha256": aggregate.document.text_sha256,
        "block_count": len(aggregate.blocks),
        "formula_count": len(aggregate.formulas),
    }


def _inspect(document_id: str, runtime: Runtime) -> dict:
    snapshot = runtime.repository.get_snapshot(document_id)
    return {
        "document": snapshot.document.model_dump(mode="json"),
        "block_count": len(snapshot.blocks),
        "formula_count": len(snapshot.formulas),
        "formulas": [
            {
                "id": formula.id,
                "style": formula.style.value,
                "line": formula.span.start_line,
                "latex_sha256": formula.latex_sha256,
            }
            for formula in snapshot.formulas
        ],
        "condition_count": len(snapshot.conditions),
        "decision_count": len(snapshot.decisions),
        "evidence_count": len(snapshot.evidence),
    }


def _verify(document_id: str, runtime: Runtime) -> dict:
    snapshot = runtime.repository.get_snapshot(document_id)
    result = runtime.verify_review.execute(document_id)
    result["formula_count"] = len(snapshot.formulas)
    return result


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _build_review(document_id: str, path: Path, runtime: Runtime) -> dict:
    aggregate = ReviewGraphAggregate.model_validate(_load_json(path))
    if aggregate.document_id != document_id:
        raise ValueError("GRAPH_DOCUMENT_MISMATCH: path and payload document IDs differ")
    built = BuildReview(runtime.graph, runtime.repository).execute(aggregate)
    return {
        "document_id": document_id,
        "edge_count": len(built.edges),
        "question_count": len(built.questions),
    }


def _recalculate(document_id: str, changed: list[str], runtime: Runtime) -> dict:
    results = runtime.recalculate_review.execute(document_id, changed_object_ids=changed)
    return {
        "document_id": document_id,
        "results": [item.model_dump(mode="json") for item in results],
    }


def _decide(document_id: str, path: Path, runtime: Runtime) -> dict:
    request = DecisionRequest.model_validate({**_load_json(path), "document_id": document_id})
    decision = RecordDecision(
        runtime.repository,
        recalculate=runtime.recalculate_review,
    ).execute(
        question_id=request.question_id,
        selected_option_ids=request.selected_option_ids,
        actor=request.actor,
        free_text=request.free_text,
        supersedes_decision_id=request.supersedes_decision_id,
        object_id=request.object_id,
        selected_status=request.selected_status,
        document_id=request.document_id,
        candidate_id=request.candidate_id,
        candidate_action=request.candidate_action,
    )
    return decision.model_dump(mode="json")


def _generate_candidates(document_id: str, path: Path, runtime: Runtime) -> dict:
    request = CandidateRequest.model_validate({**_load_json(path), "document_id": document_id})
    candidates = GenerateCandidates(runtime.candidate_provider, runtime.repository).execute(request)
    return {
        "document_id": document_id,
        "candidates": [item.model_dump(mode="json") for item in candidates],
    }


def _lean_verify(document_id: str, path: Path, runtime: Runtime) -> dict:
    request = LeanProofRequest.model_validate({**_load_json(path), "document_id": document_id})
    return (
        LeanMathlibAdapter(
            project_dir=runtime.config.lean_project_dir,
            audit_dir=runtime.config.lean_audit_dir,
            lake_command=runtime.config.lean_lake_command,
        )
        .verify(request)
        .model_dump(mode="json")
    )


def _formalize(
    document_id: str,
    prompt_version: str,
    path: Path | None,
    runtime: Runtime,
) -> dict:
    if path is None:
        candidate_set, report = runtime.create_formalization_candidates.execute(
            document_id, prompt_version=prompt_version
        )
    else:
        candidate_set = FormalizationCandidateSet.model_validate(_load_json(path))
        source_index = runtime.repository.get_source_index(document_id)
        if candidate_set.document_id != document_id:
            raise ValueError("FORMALIZATION_DOCUMENT_MISMATCH")
        if candidate_set.source_index_version != source_index.source_index_version:
            raise ValueError("FORMALIZATION_SOURCE_VERSION_MISMATCH")
        report = FormalizationCandidateValidator().validate(candidate_set, source_index)
        runtime.repository.save_formalization_candidate_set(candidate_set, report)
        if not report.valid:
            raise ValueError(
                "FORMALIZATION_CANDIDATE_INVALID: "
                + "; ".join(f"{item.code} at {item.path}" for item in report.errors)
            )
    cards = runtime.create_review_cards.execute(document_id)
    return {
        "document_id": document_id,
        "candidate_set": candidate_set.model_dump(mode="json"),
        "validation_report": report.model_dump(mode="json"),
        "review_card_count": len(cards),
    }


def _review_queue(document_id: str, runtime: Runtime) -> dict:
    cards = runtime.repository.get_review_cards(document_id)
    if not cards:
        cards = runtime.create_review_cards.execute(document_id)
    return {
        "document_id": document_id,
        "review_cards": [item.model_dump(mode="json") for item in cards],
    }


def _decide_formalization(document_id: str, path: Path, runtime: Runtime) -> dict:
    payload = SemanticDecisionInput.model_validate(_load_json(path))
    decision = HumanSemanticDecision(
        decision_id=payload.decision_id
        or "DEC-"
        + hashlib.sha256(
            f"{document_id}:{payload.review_card_id}:{datetime.now(timezone.utc).isoformat()}".encode(
                "utf-8"
            )
        ).hexdigest(),
        document_id=document_id,
        review_card_id=payload.review_card_id,
        candidate_content_hash=payload.candidate_content_hash,
        action=payload.action,
        patch=payload.patch,
        actor=payload.actor,
        decided_at=datetime.now(timezone.utc),
        supersedes_decision_id=payload.supersedes_decision_id,
    )
    return runtime.record_semantic_decision.execute(decision).model_dump(mode="json")


def _confirm(document_id: str, runtime: Runtime) -> dict:
    return runtime.confirm_formalization.execute(document_id).model_dump(mode="json")


def _prove(document_id: str, runtime: Runtime) -> dict:
    confirmed = runtime.repository.get_current_confirmed_formalization(document_id)
    tasks = runtime.repository.get_proof_tasks(document_id, confirmed.formalization_version_id)
    if not tasks:
        tasks = runtime.compile_proof_tasks.execute(document_id)
    evidence = runtime.run_proof_tasks.execute(document_id)
    return {
        "document_id": document_id,
        "formalization_version_id": confirmed.formalization_version_id,
        "task_count": len(tasks),
        "evidence": [item.model_dump(mode="json") for item in evidence],
    }


def _render_annotated(document_id: str, output: Path, runtime: Runtime) -> dict:
    result = runtime.render_annotated_copy.execute(document_id, output)
    return {
        "document_id": document_id,
        "output": str(output),
        "artifact": result["artifact"].model_dump(mode="json"),
        "files": result["files"],
    }


def _report(document_id: str, output: Path, runtime: Runtime) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    generator = GenerateReport(runtime.repository, runtime.renderer)
    html = generator.execute(
        document_id, ReportOptions(format="html", locale="zh-CN", include_full_evidence=True)
    )
    review_json = generator.execute(
        document_id, ReportOptions(format="json", locale="zh-CN", include_full_evidence=True)
    )
    (output / "review.html").write_text(html.content_ref, encoding="utf-8")
    (output / "review.json").write_text(review_json.content_ref, encoding="utf-8")
    mathjax_path = _copy_mathjax(output)
    mathjax_files = [
        mathjax_path,
        *sorted((output / "mathjax" / "fonts" / "woff-v2").glob("*.woff")),
    ]
    evidence_dir = output / "evidence"
    evidence_dir.mkdir(exist_ok=True)
    snapshot = runtime.repository.get_snapshot(document_id)
    evidence_files = []
    for evidence in snapshot.evidence:
        path = evidence_dir / f"{evidence.id}.json"
        path.write_text(evidence.model_dump_json(indent=2), encoding="utf-8")
        evidence_files.append(str(path.relative_to(output)))
    for dimensional in snapshot.dimensional_evidence:
        path = evidence_dir / f"{dimensional.id}.json"
        path.write_text(dimensional.model_dump_json(indent=2), encoding="utf-8")
        evidence_files.append(str(path.relative_to(output)))
    status_path = evidence_dir / "status-results.json"
    status_path.write_text(
        json.dumps(
            [item.model_dump(mode="json") for item in snapshot.status_results],
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    evidence_files.append(str(status_path.relative_to(output)))
    files = [
        output / "review.html",
        output / "review.json",
        *mathjax_files,
        *[output / item for item in evidence_files],
    ]
    manifest = {
        "schema_version": "1.0",
        "document_id": document_id,
        "files": {
            str(path.relative_to(output)).replace("\\", "/"): hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
            for path in files
        },
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
    )
    return {
        "document_id": document_id,
        "output": str(output),
        "files": [
            "review.html",
            "review.json",
            *[str(path.relative_to(output)).replace("\\", "/") for path in mathjax_files],
            "manifest.json",
            *evidence_files,
        ],
    }


def _copy_mathjax(output: Path) -> Path:
    target = output / "mathjax.js"
    source = resources.files("physics_review").joinpath("static", "mathjax.js")
    if not source.is_file():
        raise RuntimeError("REPORT_MATHJAX_UNAVAILABLE: packaged MathJax resource is missing")
    target.write_bytes(source.read_bytes())
    font_source = resources.files("physics_review").joinpath(
        "static", "mathjax", "fonts", "woff-v2"
    )
    if not font_source.is_dir():
        raise RuntimeError("REPORT_MATHJAX_FONTS_UNAVAILABLE: packaged MathJax fonts are missing")
    font_target = output / "mathjax" / "fonts" / "woff-v2"
    font_target.mkdir(parents=True, exist_ok=True)
    for font in font_source.iterdir():
        if font.is_file() and font.name.endswith(".woff"):
            (font_target / font.name).write_bytes(font.read_bytes())
    return target


def _serve(host: str, port: int, runtime: Runtime) -> dict:
    try:
        import uvicorn
    except ImportError as exc:
        raise RuntimeError("Uvicorn is not installed; install the web extra to run serve") from exc
    from physics_review.delivery.api import create_app

    uvicorn.run(create_app(runtime), host=host, port=port)
    return {"host": host, "port": port}


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = run(args, create_runtime(args.database))
    except (OSError, KeyError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
