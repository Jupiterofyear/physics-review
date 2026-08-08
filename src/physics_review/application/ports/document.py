from collections.abc import Sequence
from typing import Protocol

from physics_review.contracts.document import (
    DocumentReadResult,
    DocumentSource,
    FormulaRecord,
    SourceBlock,
)


class DocumentReader(Protocol):
    def read(self, source: DocumentSource) -> DocumentReadResult: ...


class BlockParser(Protocol):
    def parse(self, document: DocumentReadResult) -> list[SourceBlock]: ...


class FormulaExtractor(Protocol):
    def extract(
        self,
        document: DocumentReadResult,
        blocks: Sequence[SourceBlock],
    ) -> list[FormulaRecord]: ...
