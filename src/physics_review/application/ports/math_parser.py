from collections.abc import Sequence
from typing import Protocol

from physics_review.contracts.document import FormulaRecord
from physics_review.contracts.math import ParsedExpression, SymbolDeclaration


class MathParser(Protocol):
    def parse(
        self,
        formula: FormulaRecord,
        symbol_table: Sequence[SymbolDeclaration],
    ) -> ParsedExpression: ...
