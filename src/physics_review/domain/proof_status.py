from collections.abc import Iterable

from physics_review.contracts.proof import ProofEvidence, ProofTask


def evidence_matches_task(
    evidence: ProofEvidence, task: ProofTask, formalization_version_id: str
) -> bool:
    return (
        evidence.document_id == task.document_id
        and task.formalization_version_id == formalization_version_id
        and evidence.formalization_version_id == formalization_version_id
        and evidence.proof_task_id == task.proof_task_id
        and evidence.proposition_id == task.proposition_id
        and evidence.generated_source_sha256 == task.generated_source_sha256
    )


def current_evidence(
    evidence: Iterable[ProofEvidence],
    tasks: Iterable[ProofTask],
    formalization_version_id: str,
) -> list[ProofEvidence]:
    task_by_id = {task.proof_task_id: task for task in tasks}
    return [
        item
        for item in evidence
        if item.proof_task_id in task_by_id
        and evidence_matches_task(item, task_by_id[item.proof_task_id], formalization_version_id)
        and item.status != "stale"
    ]
