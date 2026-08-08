from physics_review.adapters.lean_review.task_runner import LeanTaskRunner
from physics_review.domain.proof_status import current_evidence


class RunProofTasks:
    def __init__(self, repository, runner: LeanTaskRunner | None = None) -> None:
        self._repository = repository
        self._runner = runner or LeanTaskRunner()

    def execute(self, document_id: str):
        confirmed = self._repository.get_current_confirmed_formalization(document_id)
        tasks = self._repository.get_proof_tasks(document_id, confirmed.formalization_version_id)
        if not tasks:
            raise ValueError("PROOF_TASKS_NOT_COMPILED")
        remaining = {task.proof_task_id: task for task in tasks}
        completed: set[str] = set()
        evidence = []
        while remaining:
            ready = [
                task
                for task in remaining.values()
                if set(task.dependency_proof_task_ids).issubset(completed)
            ]
            if not ready:
                raise ValueError("PROOF_TASK_DEPENDENCY_CYCLE")
            for task in sorted(ready, key=lambda item: item.proof_task_id):
                item = self._runner.run(task)
                self._repository.append_proof_evidence(item)
                evidence.append(item)
                completed.add(task.proof_task_id)
                remaining.pop(task.proof_task_id)
        return evidence

    def current_results(self, document_id: str):
        confirmed = self._repository.get_current_confirmed_formalization(document_id)
        tasks = self._repository.get_proof_tasks(document_id, confirmed.formalization_version_id)
        return current_evidence(
            self._repository.get_proof_evidence(document_id),
            tasks,
            confirmed.formalization_version_id,
        )
