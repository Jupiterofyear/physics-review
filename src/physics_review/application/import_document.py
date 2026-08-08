from physics_review.application.ports.document import BlockParser, DocumentReader, FormulaExtractor
from physics_review.application.ports.repository import ReviewRepository
from physics_review.contracts.document import DocumentSource, ImportedDocumentAggregate
from physics_review.contracts.source import SourceDiagnostic
from physics_review.domain.source_index import SourceIndexBuilder


class ImportDocument:
    def __init__(
        self,
        reader: DocumentReader,
        block_parser: BlockParser,
        formula_extractor: FormulaExtractor,
        repository: ReviewRepository,
    ) -> None:
        self._reader = reader
        self._block_parser = block_parser
        self._formula_extractor = formula_extractor
        self._repository = repository

    def execute(self, source: DocumentSource) -> ImportedDocumentAggregate:
        document = self._reader.read(source)
        blocks = self._block_parser.parse(document)
        scan = getattr(self._formula_extractor, "scan", None)
        if scan is not None:
            scan_result = scan(document, blocks)
            formulas = scan_result.formulas
            diagnostics = list(scan_result.diagnostics)
        else:
            formulas = self._formula_extractor.extract(document, blocks)
            diagnostics = []
        aggregate = ImportedDocumentAggregate(
            document=document.snapshot.model_copy(
                update={
                    "block_ids": [block.id for block in blocks],
                    "normalized_text": document.normalized_text,
                }
            ),
            blocks=blocks,
            formulas=formulas,
        )
        self._repository.save_import(aggregate)
        save_source_index = getattr(self._repository, "save_source_index", None)
        if save_source_index is not None:
            source_index = SourceIndexBuilder().build(
                aggregate,
                [item for item in diagnostics if isinstance(item, SourceDiagnostic)],
            )
            save_source_index(source_index)
        return aggregate
