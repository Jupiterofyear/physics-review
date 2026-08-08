import base64

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from physics_review.bootstrap import create_runtime
from physics_review.delivery.api import create_app


def test_api_runs_import_build_verify_recalculate_report_and_disabled_ai(tmp_path) -> None:
    runtime = create_runtime(tmp_path / "review.db")
    client = TestClient(create_app(runtime))

    imported = client.post(
        "/documents/import",
        json={
            "source_name": "api.md",
            "content_base64": base64.b64encode(b"$x=1$").decode("ascii"),
        },
    )
    assert imported.status_code == 200
    document_id = imported.json()["document_id"]
    inspected = client.get(f"/documents/{document_id}")
    assert inspected.status_code == 200
    formula = inspected.json()["formulas"][0]

    graph = {
        "document_id": document_id,
        "conditions": [],
        "derivations": [
            {
                "id": "STEP-API-1",
                "kind": "derivation",
                "source_span": formula["span"],
                "premise_refs": [],
                "condition_refs": [],
                "conclusion_ref": formula["id"],
                "branch_refs": [],
                "evidence_ids": [],
                "state": {
                    "fidelity": "verified",
                    "mathematical": "unverified",
                    "physical": "unverified",
                },
            }
        ],
        "conclusion_ids": [formula["id"]],
        "edges": [],
        "questions": [],
        "unresolved_issue_ids": [],
        "expressions": [],
        "symbol_declarations": [{"name": "x"}],
        "scope_parents": {"document": None},
        "status_results": [],
    }
    assert client.put(f"/documents/{document_id}/review", json=graph).status_code == 200
    assert client.post(f"/documents/{document_id}/verify", json={"force": False}).status_code == 200
    assert (
        client.post(
            f"/documents/{document_id}/recalculate",
            json={"changed_object_ids": []},
        ).status_code
        == 200
    )
    report = client.get(f"/documents/{document_id}/report")
    assert report.status_code == 200
    assert "mathjax.js" in report.text

    candidates = client.post(
        f"/documents/{document_id}/candidates",
        json={
            "document_id": document_id,
            "excerpts": [],
            "formula_records": [],
            "known_conditions": [],
            "requested_kinds": [],
            "prompt_version": "test-v1",
        },
    )
    assert candidates.status_code == 503
    assert "AI_DISABLED" in candidates.json()["detail"]
