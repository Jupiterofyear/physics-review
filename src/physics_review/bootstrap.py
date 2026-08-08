from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from physics_review.adapters.ai_disabled import (
    DisabledCandidateProvider,
    DisabledFormalizationProvider,
)
from physics_review.adapters.ai_openai import (
    DeepSeekCandidateProvider,
    DeepSeekFormalizationProvider,
)
from physics_review.adapters.formula_scanner import MarkdownFormulaScanner
from physics_review.adapters.ingest_markdown import Base64MarkdownReader, MarkdownBlockParser
from physics_review.adapters.lean_review.compiler import LeanCompiler
from physics_review.adapters.lean_review.task_runner import LeanTaskRunner
from physics_review.adapters.math_numeric import NumericSamplingBackend
from physics_review.adapters.math_sympy import SympyMathBackend
from physics_review.adapters.parser_latex import RestrictedLatexParser
from physics_review.adapters.persistence_sqlite import SqliteReviewRepository
from physics_review.adapters.reporting_jinja import JinjaReportRenderer
from physics_review.adapters.units_pint import PintDimensionalBackend
from physics_review.application.compile_proof_tasks import CompileProofTasks
from physics_review.application.confirm_formalization import ConfirmFormalization
from physics_review.application.create_formalization_candidates import CreateFormalizationCandidates
from physics_review.application.create_review_cards import CreateReviewCards
from physics_review.application.ports.candidate_provider import CandidateProvider
from physics_review.application.ports.formalization_provider import FormalizationProvider
from physics_review.application.ports.math_backend import MathBackend
from physics_review.application.record_semantic_decision import RecordSemanticDecision
from physics_review.application.render_annotated_copy import RenderAnnotatedCopy
from physics_review.application.review_workflow import RecalculateReview, VerifyReview
from physics_review.application.run_proof_tasks import RunProofTasks
from physics_review.config import RuntimeConfig
from physics_review.contracts.review import ReviewRunMetadata
from physics_review.domain.graph import DependencyGraphRules
from physics_review.domain.status import ConservativeStatusEngine


@dataclass(frozen=True)
class Runtime:
    config: RuntimeConfig
    repository: SqliteReviewRepository
    reader: Base64MarkdownReader
    block_parser: MarkdownBlockParser
    formula_scanner: MarkdownFormulaScanner
    math_parser: RestrictedLatexParser
    math_backend: MathBackend
    numeric_backend: MathBackend
    dimensional_backend: object
    candidate_provider: CandidateProvider
    formalization_provider: FormalizationProvider
    graph: DependencyGraphRules
    status_engine: ConservativeStatusEngine
    renderer: JinjaReportRenderer
    verify_review: VerifyReview
    recalculate_review: RecalculateReview
    create_formalization_candidates: CreateFormalizationCandidates
    create_review_cards: CreateReviewCards
    record_semantic_decision: RecordSemanticDecision
    confirm_formalization: ConfirmFormalization
    compile_proof_tasks: CompileProofTasks
    run_proof_tasks: RunProofTasks
    render_annotated_copy: RenderAnnotatedCopy


def create_runtime(
    database: str | Path = "physics_review.db",
    *,
    config: RuntimeConfig | None = None,
    openai_client=None,
    formalization_provider: FormalizationProvider | None = None,
    lean_runner: LeanTaskRunner | None = None,
) -> Runtime:
    config = config or RuntimeConfig.from_environment()
    candidate_provider: CandidateProvider = DisabledCandidateProvider()
    selected_formalization_provider: FormalizationProvider = (
        formalization_provider
        if formalization_provider is not None
        else DisabledFormalizationProvider()
    )
    if config.ai_enabled:
        if openai_client is None and formalization_provider is None:
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise RuntimeError("OpenAI SDK is required when AI_ENABLED is enabled") from exc
            openai_client = OpenAI(
                api_key=config.deepseek_api_key,
                base_url=config.deepseek_base_url,
            )
        if openai_client is not None:
            candidate_provider = DeepSeekCandidateProvider(
                openai_client,
                model=config.deepseek_model,
            )
            if formalization_provider is None:
                selected_formalization_provider = DeepSeekFormalizationProvider(
                    openai_client,
                    model=config.deepseek_model,
                )
    dimensional_backend = PintDimensionalBackend()
    math_backend = SympyMathBackend()
    numeric_backend = NumericSamplingBackend(
        precision_digits=config.numeric_precision_digits,
    )
    repository = SqliteReviewRepository(database)
    graph = DependencyGraphRules(scope_parents={"document": None})
    status_engine = ConservativeStatusEngine()
    run_metadata = ReviewRunMetadata(
        software_version=config.software_version,
        generated_at=datetime.now(timezone.utc),
        config_summary=config.safe_summary(),
    )
    return Runtime(
        config=config,
        repository=repository,
        reader=Base64MarkdownReader(),
        block_parser=MarkdownBlockParser(),
        formula_scanner=MarkdownFormulaScanner(),
        math_parser=RestrictedLatexParser(),
        math_backend=math_backend,
        numeric_backend=numeric_backend,
        dimensional_backend=dimensional_backend,
        candidate_provider=candidate_provider,
        formalization_provider=selected_formalization_provider,
        graph=graph,
        status_engine=status_engine,
        renderer=JinjaReportRenderer(),
        verify_review=VerifyReview(
            repository,
            [math_backend, numeric_backend],
            dimensional_backend,
            graph,
            status_engine,
            RestrictedLatexParser(),
            run_metadata=run_metadata,
        ),
        recalculate_review=RecalculateReview(repository, status_engine=status_engine),
        create_formalization_candidates=CreateFormalizationCandidates(
            repository, selected_formalization_provider
        ),
        create_review_cards=CreateReviewCards(repository),
        record_semantic_decision=RecordSemanticDecision(repository),
        confirm_formalization=ConfirmFormalization(repository),
        compile_proof_tasks=CompileProofTasks(
            repository,
            compiler=LeanCompiler(),
            toolchain_spec={"runner": "lake", "adapter_version": "2.1"},
        ),
        run_proof_tasks=RunProofTasks(
            repository,
            runner=lean_runner
            if lean_runner is not None
            else LeanTaskRunner(
                project_dir=config.lean_project_dir,
                audit_dir=config.lean_audit_dir,
                lake_command=config.lean_lake_command,
            ),
        ),
        render_annotated_copy=RenderAnnotatedCopy(repository),
    )
