from physics_review.adapters.lean_review.compiler import LeanCompiler


class CompileProofTasks:
    def __init__(
        self, repository, compiler: LeanCompiler | None = None, toolchain_spec=None
    ) -> None:
        self._repository = repository
        self._compiler = compiler or LeanCompiler()
        self._toolchain_spec = dict(toolchain_spec or {})

    def execute(self, document_id: str):
        confirmed = self._repository.get_current_confirmed_formalization(document_id)
        tasks = self._compiler.compile(confirmed, toolchain_spec=self._toolchain_spec)
        self._repository.save_proof_tasks(document_id, tasks)
        return tasks
