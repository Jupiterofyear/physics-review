import base64
import hashlib
import json
import shutil
from pathlib import Path

from physics_review.adapters.formula_scanner import MarkdownFormulaScanner
from physics_review.adapters.ingest_markdown import Base64MarkdownReader, MarkdownBlockParser
from physics_review.bootstrap import create_runtime
from physics_review.contracts.document import DocumentSource
from physics_review.delivery.cli import main

EXAMPLES = [
    Path("例子") / "优先保证driver的横向自相似性.md",
    Path("例子") / "级联PWFA中匹配betatron辐射的能量上限.md",
    Path("例子") / "自相似的矛盾-witness注入能量不变且注入发射度随N减小.md",
]


def test_sqlite_repository_round_trips_import_and_survives_reopen(tmp_path: Path, capsys) -> None:
    database = tmp_path / "review.db"
    content = b"# title\n\n$x=1$\n"
    source_path = tmp_path / "sample.md"
    source_path.write_bytes(content)

    assert main(["--database", str(database), "import", str(source_path)]) == 0
    imported = json.loads(capsys.readouterr().out)
    document_id = imported["document_id"]

    reopened = create_runtime(database)
    snapshot = reopened.repository.get_snapshot(document_id)
    assert snapshot.document.source_name == "sample.md"
    assert snapshot.formulas[0].latex_raw == "$x=1$"
    assert document_id == "DOC-" + hashlib.sha256(content).hexdigest()


def test_cli_imports_all_examples_and_builds_report(tmp_path: Path, capsys) -> None:
    database = tmp_path / "examples.db"
    document_ids = []
    for example in EXAMPLES:
        assert main(["--database", str(database), "import", str(example)]) == 0
        document_ids.append(json.loads(capsys.readouterr().out)["document_id"])

    assert len(set(document_ids)) == 3
    document_id = document_ids[0]
    assert main(["--database", str(database), "inspect", document_id]) == 0
    inspected = json.loads(capsys.readouterr().out)
    assert inspected["formula_count"] > 0

    assert main(["--database", str(database), "verify", document_id]) == 0
    verified = json.loads(capsys.readouterr().out)
    assert verified["formula_count"] == inspected["formula_count"]
    assert main(["--database", str(database), "verify", document_id]) == 0
    repeated = json.loads(capsys.readouterr().out)
    assert repeated["formula_count"] == inspected["formula_count"]

    output = tmp_path / "report"
    assert main(["--database", str(database), "report", document_id, "--output", str(output)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert {"review.html", "review.json", "manifest.json"}.issubset(report["files"])
    assert (output / "mathjax.js").stat().st_size > 1_000_000
    assert list((output / "mathjax" / "fonts" / "woff-v2").glob("*.woff"))
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert "mathjax/fonts/woff-v2/MathJax_Main-Regular.woff" in manifest["files"]
    assert (output / "review.html").exists()
    assert (output / "review.json").exists()
    assert (output / "manifest.json").exists()

    first_html = (output / "review.html").read_bytes()
    first_json = (output / "review.json").read_bytes()
    for path in output.iterdir():
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    assert main(["--database", str(database), "report", document_id, "--output", str(output)]) == 0
    capsys.readouterr()
    assert (output / "review.html").read_bytes() == first_html
    assert (output / "review.json").read_bytes() == first_json


def test_example_formula_slices_match_registered_hashes() -> None:
    reader = Base64MarkdownReader()
    scanner = MarkdownFormulaScanner()
    parser = MarkdownBlockParser()
    for example in EXAMPLES:
        document = reader.read(
            DocumentSource(
                source_name=example.name,
                content_base64=base64.b64encode(example.read_bytes()).decode("ascii"),
            )
        )
        blocks = parser.parse(document)
        formulas = scanner.extract(document, blocks)
        assert formulas
        for formula in formulas:
            raw = document.normalized_text[formula.span.start_offset : formula.span.end_offset]
            assert raw == formula.latex_raw
            assert hashlib.sha256(raw.encode("utf-8")).hexdigest() == formula.latex_sha256


def test_manual_formalization_input_appears_as_pending_review_in_report(
    tmp_path: Path, capsys
) -> None:
    database = tmp_path / "manual.db"
    source_path = tmp_path / "sample.md"
    source_path.write_text("# title\n\nAssume x is positive.\n\n$x=1$\n", encoding="utf-8")
    assert main(["--database", str(database), "import", str(source_path)]) == 0
    document_id = json.loads(capsys.readouterr().out)["document_id"]

    runtime = create_runtime(database)
    source_index = runtime.repository.get_source_index(document_id)
    paragraph = next(item for item in source_index.source_objects if item.kind.value == "paragraph")
    formula_id = source_index.formulas[0].id
    candidate_path = tmp_path / "candidate.json"
    candidate_path.write_text(
        json.dumps(
            {
                "candidate_set_id": "CSET-MANUAL",
                "document_id": document_id,
                "source_index_version": source_index.source_index_version,
                "ir_version": "logic-ir-v1",
                "prompt_version": "manual-v1",
                "provider": "human-authored-review-seed",
                "model": "manual",
                "logic_blocks": [
                    {
                        "logic_block_id": "LB-1",
                        "kind": "linear",
                        "source_object_ids": [paragraph.object_id],
                        "conclusion_formula_ids": [formula_id],
                        "condition_ids": ["COND-X-POSITIVE"],
                        "formal_proposition_ids": ["PROP-1"],
                    }
                ],
                "conditions": [
                    {
                        "condition_id": "COND-X-POSITIVE",
                        "kind": "domain",
                        "source_object_ids": [paragraph.object_id],
                        "statement": "x > 0",
                        "formal_expression": "x > 0",
                        "formal_language": "logic-ir-v1",
                        "scope_logic_block_id": "LB-1",
                        "required_by_ids": ["PROP-1"],
                        "origin": "explicit-text",
                    }
                ],
                "formal_propositions": [
                    {
                        "proposition_id": "PROP-1",
                        "logic_block_id": "LB-1",
                        "assumption_refs": ["COND-X-POSITIVE"],
                        "conclusion_formula_ids": [formula_id],
                        "relation_kind": "assertion",
                        "formal_ir": {"operator": "atom", "value": "P"},
                        "source_object_ids": [paragraph.object_id],
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    assert (
        main(
            [
                "--database",
                str(database),
                "formalize",
                document_id,
                "--input",
                str(candidate_path),
            ]
        )
        == 0
    )
    formalized = json.loads(capsys.readouterr().out)
    assert formalized["validation_report"]["valid"] is True
    assert formalized["review_card_count"] == 1

    output = tmp_path / "report"
    assert main(["--database", str(database), "report", document_id, "--output", str(output)]) == 0
    capsys.readouterr()
    html = (output / "review.html").read_text(encoding="utf-8")
    payload = json.loads((output / "review.json").read_text(encoding="utf-8"))
    assert "形式化待审核队列" in html
    assert "待人工确认" in html
    assert "COND-X-POSITIVE" in html
    assert payload["formalization_review"]["review_cards"][0]["review_card_id"]
