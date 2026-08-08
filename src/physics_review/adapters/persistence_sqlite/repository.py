import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from physics_review.contracts.annotation import AnnotatedArtifact
from physics_review.contracts.document import DocumentSnapshot
from physics_review.contracts.formalization import (
    CandidateValidationReport,
    ConfirmedFormalization,
    FormalizationCandidateSet,
    HumanSemanticDecision,
    ReviewCard,
)
from physics_review.contracts.math import ParsedExpression
from physics_review.contracts.proof import ProofEvidence, ProofTask
from physics_review.contracts.reasoning import StatusEvaluationResult
from physics_review.contracts.review import (
    BackendEvidence,
    Candidate,
    HumanDecision,
    ReviewGraphAggregate,
    ReviewRunMetadata,
    ReviewSnapshot,
)
from physics_review.contracts.source import SourceIndex
from physics_review.contracts.verification import DimensionalEvidence


class SqliteReviewRepository:
    SCHEMA_VERSION = 3

    def __init__(self, database: str | Path) -> None:
        self._database = str(database)
        self._memory_connection = (
            sqlite3.connect(":memory:") if self._database == ":memory:" else None
        )
        if self._database != ":memory:":
            Path(self._database).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        if self._memory_connection is not None:
            self._memory_connection.row_factory = sqlite3.Row
            return self._memory_connection
        connection = sqlite3.connect(self._database)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if connection is not self._memory_connection:
                connection.close()

    def close(self) -> None:
        if self._memory_connection is not None:
            self._memory_connection.close()
            self._memory_connection = None

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            row = connection.execute(
                "SELECT value FROM schema_meta WHERE key = 'schema_version'"
            ).fetchone()
            if row is None:
                version = 0
            else:
                try:
                    version = int(row["value"])
                except (TypeError, ValueError) as exc:
                    raise RuntimeError("STORE_INVALID_SCHEMA_VERSION") from exc
            if version > self.SCHEMA_VERSION:
                raise RuntimeError(f"STORE_SCHEMA_TOO_NEW: {version} > {self.SCHEMA_VERSION}")
            for target in range(version + 1, self.SCHEMA_VERSION + 1):
                self._migrate(connection, target)
            self._ensure_formalization_tables(connection)

    @staticmethod
    def _migrate(connection: sqlite3.Connection, target: int) -> None:
        if target == 1:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS document_imports (
                    document_id TEXT PRIMARY KEY, payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS review_graphs (
                    document_id TEXT PRIMARY KEY, payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS backend_evidence (
                    evidence_id TEXT PRIMARY KEY, obligation_id TEXT NOT NULL,
                    document_id TEXT, payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS human_decisions (
                    decision_id TEXT PRIMARY KEY, question_id TEXT NOT NULL,
                    document_id TEXT, payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS candidates (
                    candidate_id TEXT PRIMARY KEY, document_id TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS dimensional_evidence (
                    evidence_id TEXT PRIMARY KEY, document_id TEXT, payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS parsed_expressions (
                    document_id TEXT PRIMARY KEY, payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS status_results (
                    document_id TEXT PRIMARY KEY, payload TEXT NOT NULL
                );
                """
            )
        elif target == 2:
            for table in ("backend_evidence", "human_decisions"):
                columns = {
                    row["name"]
                    for row in connection.execute(f"PRAGMA table_info({table})").fetchall()
                }
                if "document_id" not in columns:
                    connection.execute(f"ALTER TABLE {table} ADD COLUMN document_id TEXT")
        elif target == 3:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS review_submissions (
                    submission_id TEXT PRIMARY KEY,
                    document_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )"""
            )
        else:
            raise RuntimeError(f"STORE_UNKNOWN_MIGRATION: {target}")
        connection.execute(
            "INSERT INTO schema_meta(key, value) VALUES ('schema_version', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (str(target),),
        )

    @staticmethod
    def _ensure_formalization_tables(connection: sqlite3.Connection) -> None:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS source_indexes(
                document_id TEXT PRIMARY KEY,
                source_index_version TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS formalization_candidate_sets(
                candidate_set_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                source_index_version TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS candidate_validation_reports(
                candidate_set_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS review_cards(
                review_card_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS semantic_decisions(
                decision_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                review_card_id TEXT NOT NULL,
                candidate_content_hash TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS confirmed_formalizations(
                formalization_version_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                source_index_version TEXT NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS proof_tasks(
                proof_task_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                formalization_version_id TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS proof_evidence(
                proof_evidence_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                proof_task_id TEXT NOT NULL,
                formalization_version_id TEXT NOT NULL,
                generated_source_sha256 TEXT NOT NULL,
                status TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS annotated_artifacts(
                artifact_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                formalization_version_id TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            """
        )

    def save_import(self, aggregate) -> None:
        document = aggregate.document
        if not isinstance(document, DocumentSnapshot):
            raise TypeError("aggregate.document must be a DocumentSnapshot")
        payload = aggregate.model_dump_json()
        try:
            with self._connection() as connection:
                connection.execute(
                    "INSERT INTO document_imports(document_id, payload) VALUES (?, ?)",
                    (document.id, payload),
                )
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"document already exists: {document.id}") from exc

    def append_evidence(self, evidence: BackendEvidence) -> None:
        with self._connection() as connection:
            payload = evidence.model_dump_json()
            existing = connection.execute(
                "SELECT payload FROM backend_evidence WHERE evidence_id = ?", (evidence.id,)
            ).fetchone()
            if existing is not None:
                if self._stable_evidence_payload(
                    existing["payload"]
                ) != self._stable_evidence_payload(payload):
                    raise ValueError(f"evidence id collision: {evidence.id}")
                return
            connection.execute(
                "INSERT INTO backend_evidence(evidence_id, obligation_id, document_id, payload) VALUES (?, ?, ?, ?)",
                (evidence.id, evidence.obligation_id, evidence.document_id, payload),
            )

    @staticmethod
    def _stable_evidence_payload(payload: str) -> str:
        value = json.loads(payload)
        value.pop("created_at", None)
        value.pop("duration_ms", None)
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    @staticmethod
    def _stable_json_payload(payload: str) -> str:
        return json.dumps(
            json.loads(payload), ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )

    @staticmethod
    def _stable_artifact_payload(payload: str) -> str:
        value = json.loads(payload)
        value.pop("generated_at", None)
        value.pop("output_directory", None)
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    def append_decision(self, decision: HumanDecision) -> None:
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO human_decisions(decision_id, question_id, document_id, payload) VALUES (?, ?, ?, ?)",
                (
                    decision.id,
                    decision.question_id,
                    decision.document_id,
                    decision.model_dump_json(),
                ),
            )

    def append_dimensional_evidence(self, evidence: DimensionalEvidence) -> None:
        with self._connection() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO dimensional_evidence(evidence_id, document_id, payload) VALUES (?, ?, ?)",
                (evidence.id, evidence.document_id, evidence.model_dump_json()),
            )

    def save_expressions(self, document_id: str, expressions: list[ParsedExpression]) -> None:
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO parsed_expressions(document_id, payload) VALUES (?, ?) "
                "ON CONFLICT(document_id) DO UPDATE SET payload = excluded.payload",
                (
                    document_id,
                    json.dumps(
                        [item.model_dump(mode="json") for item in expressions], ensure_ascii=False
                    ),
                ),
            )

    def save_status_results(self, document_id: str, results: list[StatusEvaluationResult]) -> None:
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO status_results(document_id, payload) VALUES (?, ?) "
                "ON CONFLICT(document_id) DO UPDATE SET payload = excluded.payload",
                (
                    document_id,
                    json.dumps(
                        [item.model_dump(mode="json") for item in results], ensure_ascii=False
                    ),
                ),
            )

    def save_review_submission(
        self,
        document_id: str,
        graph: ReviewGraphAggregate,
        expressions: list[ParsedExpression],
        evidence: list[BackendEvidence],
        dimensional_evidence: list[DimensionalEvidence],
        status_results: list[StatusEvaluationResult],
        decisions: list[HumanDecision] | None = None,
        run_metadata: ReviewRunMetadata | None = None,
    ) -> None:
        if graph.document_id != document_id:
            raise ValueError("STORE_DOCUMENT_MISMATCH: review submission document IDs differ")
        if run_metadata is not None:
            graph = graph.model_copy(update={"run_metadata": run_metadata})
        decisions = decisions or []
        with self._connection() as connection:
            if (
                connection.execute(
                    "SELECT 1 FROM document_imports WHERE document_id = ?", (document_id,)
                ).fetchone()
                is None
            ):
                raise KeyError(f"unknown document: {document_id}")
            connection.execute(
                "INSERT INTO review_graphs(document_id, payload) VALUES (?, ?) "
                "ON CONFLICT(document_id) DO UPDATE SET payload = excluded.payload",
                (document_id, graph.model_dump_json()),
            )
            connection.execute(
                "INSERT INTO parsed_expressions(document_id, payload) VALUES (?, ?) "
                "ON CONFLICT(document_id) DO UPDATE SET payload = excluded.payload",
                (
                    document_id,
                    json.dumps(
                        [item.model_dump(mode="json") for item in expressions], ensure_ascii=False
                    ),
                ),
            )
            connection.execute(
                "INSERT INTO status_results(document_id, payload) VALUES (?, ?) "
                "ON CONFLICT(document_id) DO UPDATE SET payload = excluded.payload",
                (
                    document_id,
                    json.dumps(
                        [item.model_dump(mode="json") for item in status_results],
                        ensure_ascii=False,
                    ),
                ),
            )
            for item in evidence:
                if item.document_id not in {None, document_id}:
                    raise ValueError("STORE_EVIDENCE_DOCUMENT_MISMATCH")
                item = item.model_copy(update={"document_id": document_id})
                payload = item.model_dump_json()
                existing = connection.execute(
                    "SELECT payload FROM backend_evidence WHERE evidence_id = ?", (item.id,)
                ).fetchone()
                if existing is not None:
                    if self._stable_evidence_payload(
                        existing["payload"]
                    ) != self._stable_evidence_payload(payload):
                        raise ValueError(f"evidence id collision: {item.id}")
                    continue
                connection.execute(
                    "INSERT INTO backend_evidence(evidence_id, obligation_id, document_id, payload) VALUES (?, ?, ?, ?)",
                    (item.id, item.obligation_id, item.document_id or document_id, payload),
                )
            for dimensional_item in dimensional_evidence:
                if dimensional_item.document_id not in {None, document_id}:
                    raise ValueError("STORE_DIMENSIONAL_DOCUMENT_MISMATCH")
                dimensional_item = dimensional_item.model_copy(update={"document_id": document_id})
                payload = dimensional_item.model_dump_json()
                existing = connection.execute(
                    "SELECT payload FROM dimensional_evidence WHERE evidence_id = ?",
                    (dimensional_item.id,),
                ).fetchone()
                if existing is not None:
                    if self._stable_json_payload(existing["payload"]) != self._stable_json_payload(
                        payload
                    ):
                        raise ValueError(
                            f"dimensional evidence id collision: {dimensional_item.id}"
                        )
                    continue
                connection.execute(
                    "INSERT INTO dimensional_evidence(evidence_id, document_id, payload) VALUES (?, ?, ?)",
                    (dimensional_item.id, dimensional_item.document_id or document_id, payload),
                )
            for decision_item in decisions:
                if decision_item.document_id not in {None, document_id}:
                    raise ValueError("STORE_DECISION_DOCUMENT_MISMATCH")
                owned = decision_item.model_copy(update={"document_id": document_id})
                existing = connection.execute(
                    "SELECT payload FROM human_decisions WHERE decision_id = ?", (owned.id,)
                ).fetchone()
                if existing is not None:
                    if self._stable_json_payload(existing["payload"]) != self._stable_json_payload(
                        owned.model_dump_json()
                    ):
                        raise ValueError(f"decision id collision: {owned.id}")
                    continue
                connection.execute(
                    "INSERT INTO human_decisions(decision_id, question_id, document_id, payload) VALUES (?, ?, ?, ?)",
                    (owned.id, owned.question_id, document_id, owned.model_dump_json()),
                )
            submission_payload = {
                "graph": graph.model_dump(mode="json"),
                "expressions": [item.model_dump(mode="json") for item in expressions],
                "evidence_ids": [item.id for item in evidence],
                "dimensional_evidence_ids": [item.id for item in dimensional_evidence],
                "decision_ids": [item.id for item in decisions],
                "status_results": [item.model_dump(mode="json") for item in status_results],
            }
            generated_at = datetime.now(timezone.utc).isoformat()
            submission_id = (
                "SUB-"
                + hashlib.sha256(
                    (
                        document_id + generated_at + json.dumps(submission_payload, sort_keys=True)
                    ).encode("utf-8")
                ).hexdigest()
            )
            connection.execute(
                "INSERT INTO review_submissions(submission_id, document_id, payload, created_at) VALUES (?, ?, ?, ?)",
                (
                    submission_id,
                    document_id,
                    json.dumps(submission_payload, ensure_ascii=False),
                    generated_at,
                ),
            )

    def save_review_graph(self, graph: ReviewGraphAggregate) -> None:
        with self._connection() as connection:
            if (
                connection.execute(
                    "SELECT 1 FROM document_imports WHERE document_id = ?", (graph.document_id,)
                ).fetchone()
                is None
            ):
                raise KeyError(f"unknown document: {graph.document_id}")
            connection.execute(
                "INSERT INTO review_graphs(document_id, payload) VALUES (?, ?) "
                "ON CONFLICT(document_id) DO UPDATE SET payload = excluded.payload",
                (graph.document_id, graph.model_dump_json()),
            )

    def append_candidates(self, document_id: str, candidates: list[Candidate]) -> None:
        with self._connection() as connection:
            if (
                connection.execute(
                    "SELECT 1 FROM document_imports WHERE document_id = ?", (document_id,)
                ).fetchone()
                is None
            ):
                raise KeyError(f"unknown document: {document_id}")
            connection.executemany(
                "INSERT INTO candidates(candidate_id, document_id, payload) VALUES (?, ?, ?)",
                [(item.id, document_id, item.model_dump_json()) for item in candidates],
            )

    def get_snapshot(self, document_id: str) -> ReviewSnapshot:
        with self._connection() as connection:
            imported_row = connection.execute(
                "SELECT payload FROM document_imports WHERE document_id = ?", (document_id,)
            ).fetchone()
            if imported_row is None:
                raise KeyError(f"unknown document: {document_id}")
            graph_row = connection.execute(
                "SELECT payload FROM review_graphs WHERE document_id = ?", (document_id,)
            ).fetchone()
            candidate_rows = connection.execute(
                "SELECT payload FROM candidates WHERE document_id = ? ORDER BY rowid",
                (document_id,),
            ).fetchall()
            expressions_row = connection.execute(
                "SELECT payload FROM parsed_expressions WHERE document_id = ?", (document_id,)
            ).fetchone()
            status_row = connection.execute(
                "SELECT payload FROM status_results WHERE document_id = ?", (document_id,)
            ).fetchone()
            dimensional_rows = connection.execute(
                "SELECT payload FROM dimensional_evidence WHERE document_id = ? ORDER BY rowid",
                (document_id,),
            ).fetchall()

        aggregate = json.loads(imported_row["payload"])
        graph = json.loads(graph_row["payload"]) if graph_row else {}
        with self._connection() as connection:
            all_evidence_rows = connection.execute(
                "SELECT document_id, payload FROM backend_evidence ORDER BY rowid"
            ).fetchall()
            evidence_rows = [row for row in all_evidence_rows if row["document_id"] == document_id]
            all_decision_rows = connection.execute(
                "SELECT payload FROM human_decisions ORDER BY rowid"
            ).fetchall()
            decision_rows = [row for row in all_decision_rows if row["document_id"] == document_id]
        return ReviewSnapshot(
            document=aggregate["document"],
            blocks=aggregate.get("blocks", []),
            formulas=aggregate.get("formulas", []),
            conditions=graph.get("conditions", []),
            derivations=graph.get("derivations", []),
            conclusion_ids=graph.get("conclusion_ids", []),
            edges=graph.get("edges", []),
            questions=graph.get("questions", []),
            unresolved_issue_ids=graph.get("unresolved_issue_ids", []),
            evidence=[json.loads(row["payload"]) for row in evidence_rows],
            expressions=json.loads(expressions_row["payload"]) if expressions_row else [],
            symbol_declarations=graph.get(
                "symbol_declarations",
                [
                    item
                    for expression in (
                        json.loads(expressions_row["payload"]) if expressions_row else []
                    )
                    for item in expression.get("declarations", [])
                ],
            ),
            scope_parents=graph.get("scope_parents", {"document": None}),
            dimensional_evidence=[json.loads(row["payload"]) for row in dimensional_rows],
            decisions=[json.loads(row["payload"]) for row in decision_rows],
            candidates=[json.loads(row["payload"]) for row in candidate_rows],
            status_results=json.loads(status_row["payload"]) if status_row else [],
            run_metadata=graph.get("run_metadata"),
        )

    def save_source_index(self, source_index: SourceIndex) -> None:
        self._require_document(source_index.document_id)
        payload = source_index.model_dump_json()
        with self._connection() as connection:
            existing = connection.execute(
                "SELECT payload FROM source_indexes WHERE document_id = ?",
                (source_index.document_id,),
            ).fetchone()
            if existing is not None:
                if self._stable_json_payload(existing["payload"]) != self._stable_json_payload(
                    payload
                ):
                    raise ValueError(f"source index collision: {source_index.document_id}")
                return
            connection.execute(
                "INSERT INTO source_indexes(document_id, source_index_version, payload) VALUES (?, ?, ?)",
                (source_index.document_id, source_index.source_index_version, payload),
            )

    def get_source_index(self, document_id: str) -> SourceIndex:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT payload FROM source_indexes WHERE document_id = ?", (document_id,)
            ).fetchone()
        if row is None:
            raise KeyError(f"source index not found: {document_id}")
        return SourceIndex.model_validate(json.loads(row["payload"]))

    def save_formalization_candidate_set(
        self, candidate_set: FormalizationCandidateSet, report: CandidateValidationReport
    ) -> None:
        self._require_document(candidate_set.document_id)
        if report.candidate_set_id != candidate_set.candidate_set_id:
            raise ValueError("FORMALIZATION_REPORT_CANDIDATE_MISMATCH")
        payload = candidate_set.model_dump_json()
        report_payload = report.model_dump_json()
        created_at = datetime.now(timezone.utc).isoformat()
        with self._connection() as connection:
            existing = connection.execute(
                "SELECT payload FROM formalization_candidate_sets WHERE candidate_set_id = ?",
                (candidate_set.candidate_set_id,),
            ).fetchone()
            if existing is not None:
                existing_report = connection.execute(
                    "SELECT payload FROM candidate_validation_reports WHERE candidate_set_id = ?",
                    (candidate_set.candidate_set_id,),
                ).fetchone()
                if (
                    self._stable_json_payload(existing["payload"])
                    != self._stable_json_payload(payload)
                    or existing_report is None
                    or self._stable_json_payload(existing_report["payload"])
                    != self._stable_json_payload(report_payload)
                ):
                    raise ValueError(f"candidate set collision: {candidate_set.candidate_set_id}")
                return
            connection.execute(
                "INSERT INTO formalization_candidate_sets(candidate_set_id, document_id, source_index_version, payload, created_at) VALUES (?, ?, ?, ?, ?)",
                (
                    candidate_set.candidate_set_id,
                    candidate_set.document_id,
                    candidate_set.source_index_version,
                    payload,
                    created_at,
                ),
            )
            connection.execute(
                "INSERT INTO candidate_validation_reports(candidate_set_id, document_id, payload) VALUES (?, ?, ?)",
                (candidate_set.candidate_set_id, candidate_set.document_id, report_payload),
            )

    def get_current_formalization_candidate_set(
        self, document_id: str
    ) -> tuple[FormalizationCandidateSet, CandidateValidationReport]:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT candidate_set_id, payload FROM formalization_candidate_sets WHERE document_id = ? ORDER BY rowid DESC LIMIT 1",
                (document_id,),
            ).fetchone()
            if row is None:
                raise KeyError(f"formalization candidates not found: {document_id}")
            report_row = connection.execute(
                "SELECT payload FROM candidate_validation_reports WHERE candidate_set_id = ?",
                (row["candidate_set_id"],),
            ).fetchone()
        if report_row is None:
            raise RuntimeError("FORMALIZATION_REPORT_MISSING")
        return (
            FormalizationCandidateSet.model_validate(json.loads(row["payload"])),
            CandidateValidationReport.model_validate(json.loads(report_row["payload"])),
        )

    def save_review_cards(self, document_id: str, cards: list[ReviewCard]) -> None:
        self._require_document(document_id)
        if any(card.document_id != document_id for card in cards):
            raise ValueError("REVIEW_CARD_DOCUMENT_MISMATCH")
        with self._connection() as connection:
            connection.execute("DELETE FROM review_cards WHERE document_id = ?", (document_id,))
            for card in cards:
                connection.execute(
                    "INSERT INTO review_cards(review_card_id, document_id, payload) VALUES (?, ?, ?) "
                    "ON CONFLICT(review_card_id) DO UPDATE SET document_id = excluded.document_id, payload = excluded.payload",
                    (card.review_card_id, document_id, card.model_dump_json()),
                )

    def get_review_cards(self, document_id: str) -> list[ReviewCard]:
        with self._connection() as connection:
            current_candidate = connection.execute(
                "SELECT candidate_set_id FROM formalization_candidate_sets WHERE document_id = ? ORDER BY rowid DESC LIMIT 1",
                (document_id,),
            ).fetchone()
            rows = connection.execute(
                "SELECT payload FROM review_cards WHERE document_id = ? ORDER BY rowid",
                (document_id,),
            ).fetchall()
        current_candidate_set_id = (
            current_candidate["candidate_set_id"] if current_candidate else None
        )
        cards = [ReviewCard.model_validate(json.loads(row["payload"])) for row in rows]
        if current_candidate_set_id is None:
            return cards
        return [card for card in cards if card.candidate_set_id == current_candidate_set_id]

    def save_semantic_decision(self, decision: HumanSemanticDecision) -> None:
        self._require_document(decision.document_id)
        with self._connection() as connection:
            existing = connection.execute(
                "SELECT payload FROM semantic_decisions WHERE decision_id = ?",
                (decision.decision_id,),
            ).fetchone()
            payload = decision.model_dump_json()
            if existing is not None:
                if self._stable_json_payload(existing["payload"]) != self._stable_json_payload(
                    payload
                ):
                    raise ValueError(f"decision id collision: {decision.decision_id}")
                return
            connection.execute(
                "INSERT INTO semantic_decisions(decision_id, document_id, review_card_id, candidate_content_hash, payload) VALUES (?, ?, ?, ?, ?)",
                (
                    decision.decision_id,
                    decision.document_id,
                    decision.review_card_id,
                    decision.candidate_content_hash,
                    payload,
                ),
            )

    def get_semantic_decisions(self, document_id: str) -> list[HumanSemanticDecision]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT payload FROM semantic_decisions WHERE document_id = ? ORDER BY rowid",
                (document_id,),
            ).fetchall()
        return [HumanSemanticDecision.model_validate(json.loads(row["payload"])) for row in rows]

    def save_confirmed_formalization(self, value: ConfirmedFormalization) -> None:
        self._require_document(value.document_id)
        payload = value.model_dump_json()
        with self._connection() as connection:
            existing = connection.execute(
                "SELECT payload FROM confirmed_formalizations WHERE formalization_version_id = ?",
                (value.formalization_version_id,),
            ).fetchone()
            if existing is not None:
                if self._stable_json_payload(existing["payload"]) != self._stable_json_payload(
                    payload
                ):
                    raise ValueError(
                        f"formalization version collision: {value.formalization_version_id}"
                    )
                return
            connection.execute(
                "INSERT INTO confirmed_formalizations(formalization_version_id, document_id, source_index_version, payload, created_at) VALUES (?, ?, ?, ?, ?)",
                (
                    value.formalization_version_id,
                    value.document_id,
                    value.source_index_version,
                    payload,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

    def get_current_confirmed_formalization(self, document_id: str) -> ConfirmedFormalization:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT payload FROM confirmed_formalizations WHERE document_id = ? ORDER BY rowid DESC LIMIT 1",
                (document_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"confirmed formalization not found: {document_id}")
        return ConfirmedFormalization.model_validate(json.loads(row["payload"]))

    def save_proof_tasks(self, document_id: str, tasks: list[ProofTask]) -> None:
        self._require_document(document_id)
        with self._connection() as connection:
            for task in tasks:
                if task.document_id != document_id:
                    raise ValueError("PROOF_TASK_DOCUMENT_MISMATCH")
                existing = connection.execute(
                    "SELECT payload FROM proof_tasks WHERE proof_task_id = ?", (task.proof_task_id,)
                ).fetchone()
                payload = task.model_dump_json()
                if existing is not None:
                    if self._stable_json_payload(existing["payload"]) != self._stable_json_payload(
                        payload
                    ):
                        raise ValueError(f"proof task collision: {task.proof_task_id}")
                    continue
                connection.execute(
                    "INSERT INTO proof_tasks(proof_task_id, document_id, formalization_version_id, payload) VALUES (?, ?, ?, ?)",
                    (task.proof_task_id, document_id, task.formalization_version_id, payload),
                )

    def get_proof_tasks(self, document_id: str, formalization_version_id: str) -> list[ProofTask]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT payload FROM proof_tasks WHERE document_id = ? AND formalization_version_id = ? ORDER BY rowid",
                (document_id, formalization_version_id),
            ).fetchall()
        return [ProofTask.model_validate(json.loads(row["payload"])) for row in rows]

    def append_proof_evidence(self, evidence: ProofEvidence) -> None:
        self._require_document(evidence.document_id)
        payload = evidence.model_dump_json()
        with self._connection() as connection:
            existing = connection.execute(
                "SELECT payload FROM proof_evidence WHERE proof_evidence_id = ?",
                (evidence.proof_evidence_id,),
            ).fetchone()
            if existing is not None:
                if self._stable_json_payload(existing["payload"]) != self._stable_json_payload(
                    payload
                ):
                    raise ValueError(f"proof evidence collision: {evidence.proof_evidence_id}")
                return
            connection.execute(
                "INSERT INTO proof_evidence(proof_evidence_id, document_id, proof_task_id, formalization_version_id, generated_source_sha256, status, payload) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    evidence.proof_evidence_id,
                    evidence.document_id,
                    evidence.proof_task_id,
                    evidence.formalization_version_id,
                    evidence.generated_source_sha256,
                    evidence.status,
                    payload,
                ),
            )

    def get_proof_evidence(self, document_id: str) -> list[ProofEvidence]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT payload FROM proof_evidence WHERE document_id = ? ORDER BY rowid",
                (document_id,),
            ).fetchall()
        return [ProofEvidence.model_validate(json.loads(row["payload"])) for row in rows]

    def save_annotated_artifact(self, artifact: AnnotatedArtifact) -> None:
        self._require_document(artifact.document_id)
        payload = artifact.model_dump_json()
        with self._connection() as connection:
            existing = connection.execute(
                "SELECT payload FROM annotated_artifacts WHERE artifact_id = ?",
                (artifact.artifact_id,),
            ).fetchone()
            if existing is not None:
                if self._stable_artifact_payload(
                    existing["payload"]
                ) != self._stable_artifact_payload(payload):
                    raise ValueError(f"artifact collision: {artifact.artifact_id}")
                connection.execute(
                    "UPDATE annotated_artifacts SET document_id = ?, formalization_version_id = ?, payload = ? WHERE artifact_id = ?",
                    (
                        artifact.document_id,
                        artifact.formalization_version_id,
                        payload,
                        artifact.artifact_id,
                    ),
                )
                return
            connection.execute(
                "INSERT INTO annotated_artifacts(artifact_id, document_id, formalization_version_id, payload) VALUES (?, ?, ?, ?)",
                (
                    artifact.artifact_id,
                    artifact.document_id,
                    artifact.formalization_version_id,
                    payload,
                ),
            )

    def get_annotated_artifact(self, document_id: str) -> AnnotatedArtifact | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT payload FROM annotated_artifacts WHERE document_id = ? ORDER BY rowid DESC LIMIT 1",
                (document_id,),
            ).fetchone()
        return AnnotatedArtifact.model_validate(json.loads(row["payload"])) if row else None

    def _require_document(self, document_id: str) -> None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT 1 FROM document_imports WHERE document_id = ?", (document_id,)
            ).fetchone()
        if row is None:
            raise KeyError(f"unknown document: {document_id}")
