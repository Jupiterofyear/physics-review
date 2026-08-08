from collections.abc import Sequence
from typing import Protocol

from physics_review.contracts.reasoning import GraphReport
from physics_review.contracts.review import DependencyEdge


class DependencyGraph(Protocol):
    def validate(self, nodes: Sequence[str], edges: Sequence[DependencyEdge]) -> GraphReport: ...

    def ancestors(self, object_id: str) -> set[str]: ...

    def descendants(self, object_id: str) -> set[str]: ...

    def affected_by(self, object_id: str) -> set[str]: ...

    def topological_order(self) -> list[str]: ...
