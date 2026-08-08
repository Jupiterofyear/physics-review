from collections import defaultdict, deque
from collections.abc import Mapping, Sequence
from typing import cast

from physics_review.contracts.reasoning import GraphIssue, GraphReport
from physics_review.contracts.review import DependencyEdge


class DependencyGraphRules:
    def __init__(
        self,
        *,
        scope_parents: Mapping[str, str | None] | None = None,
        incompatible_scopes: Sequence[tuple[str, str]] = (),
    ) -> None:
        self._scope_parents = dict(scope_parents or {})
        self._incompatible_scopes = {frozenset(pair) for pair in incompatible_scopes}
        self._nodes: set[str] = set()
        self._edges: list[DependencyEdge] = []
        self._outgoing: dict[str, set[str]] = defaultdict(set)
        self._incoming: dict[str, set[str]] = defaultdict(set)

    def with_scope_parents(self, scope_parents: Mapping[str, str | None]) -> "DependencyGraphRules":
        return DependencyGraphRules(
            scope_parents=scope_parents,
            incompatible_scopes=[
                cast(tuple[str, str], tuple(scope_pair)) for scope_pair in self._incompatible_scopes
            ],
        )

    def validate(self, nodes: Sequence[str], edges: Sequence[DependencyEdge]) -> GraphReport:
        self._nodes = set(nodes)
        self._edges = list(edges)
        self._outgoing = defaultdict(set)
        self._incoming = defaultdict(set)
        issues: list[GraphIssue] = []
        for edge in self._edges:
            if edge.from_ref not in self._nodes:
                issues.append(self._issue("GRAPH_DANGLING_FROM", edge.from_ref, edge.to_ref))
            if edge.to_ref not in self._nodes:
                issues.append(self._issue("GRAPH_DANGLING_TO", edge.from_ref, edge.to_ref))
            if edge.from_ref in self._nodes and edge.to_ref in self._nodes:
                self._outgoing[edge.from_ref].add(edge.to_ref)
                self._incoming[edge.to_ref].add(edge.from_ref)

            if edge.scope_ref not in self._scope_parents and edge.scope_ref not in self._nodes:
                issues.append(
                    GraphIssue(
                        code="GRAPH_UNKNOWN_SCOPE",
                        message=f"edge scope does not exist: {edge.scope_ref}",
                        object_refs=[edge.id, edge.scope_ref],
                        severity="error",
                    )
                )
            if self._is_branch_leak(edge):
                issues.append(
                    GraphIssue(
                        code="GRAPH_BRANCH_LEAK",
                        message="a branch-scoped dependency leaves its branch without an explicit export relation",
                        object_refs=[edge.from_ref, edge.to_ref, edge.scope_ref],
                        severity="error",
                    )
                )

        for left, right in self._incompatible_scopes:
            if self._mixes_incompatible_scopes(left, right):
                issues.append(
                    GraphIssue(
                        code="GRAPH_INCOMPATIBLE_BRANCH_MIX",
                        message="incompatible model branches are mixed in one conclusion",
                        object_refs=[left, right],
                        severity="error",
                    )
                )

        topological_order, has_cycle = self._topological_order()
        if has_cycle:
            issues.append(
                GraphIssue(
                    code="GRAPH_CYCLE",
                    message="dependency graph contains a cycle",
                    object_refs=self._cycle_nodes(),
                    severity="error",
                )
            )
        return GraphReport(
            valid=not any(issue.severity == "error" for issue in issues),
            issues=issues,
            topological_order=topological_order,
        )

    def ancestors(self, object_id: str) -> set[str]:
        self._require_node(object_id)
        result: set[str] = set()
        queue = deque(self._incoming[object_id])
        while queue:
            current = queue.popleft()
            if current in result:
                continue
            result.add(current)
            queue.extend(self._incoming[current])
        return result

    def descendants(self, object_id: str) -> set[str]:
        self._require_node(object_id)
        result: set[str] = set()
        queue = deque(self._outgoing[object_id])
        while queue:
            current = queue.popleft()
            if current in result:
                continue
            result.add(current)
            queue.extend(self._outgoing[current])
        return result

    def topological_order(self) -> list[str]:
        order, has_cycle = self._topological_order()
        if has_cycle:
            raise ValueError("GRAPH_CYCLE: topological order is undefined for a cyclic graph")
        return order

    def affected_by(self, object_id: str) -> set[str]:
        return {object_id} | self.descendants(object_id)

    def _topological_order(self) -> tuple[list[str], bool]:
        indegree = {node: len(self._incoming[node]) for node in self._nodes}
        queue = deque(sorted(node for node, degree in indegree.items() if degree == 0))
        order: list[str] = []
        while queue:
            current = queue.popleft()
            order.append(current)
            for child in sorted(self._outgoing[current]):
                indegree[child] -= 1
                if indegree[child] == 0:
                    queue.append(child)
        return order, len(order) != len(self._nodes)

    def _cycle_nodes(self) -> list[str]:
        order, _ = self._topological_order()
        return sorted(self._nodes.difference(order))

    def _is_branch_leak(self, edge: DependencyEdge) -> bool:
        source_scope = edge.scope_ref
        if source_scope not in self._scope_parents or self._scope_parents[source_scope] is None:
            return False
        return edge.relation not in {
            "branch-conclusion",
            "model-refinement",
            "explicit-export",
        }

    def _mixes_incompatible_scopes(self, left: str, right: str) -> bool:
        incoming_scope_sets: dict[str, set[str]] = defaultdict(set)
        for edge in self._edges:
            if edge.scope_ref in self._scope_parents:
                incoming_scope_sets[edge.to_ref].add(edge.scope_ref)
        return any(left in scopes and right in scopes for scopes in incoming_scope_sets.values())

    def _scope_of(self, object_id: str) -> str | None:
        if object_id in self._scope_parents:
            return object_id
        return None

    def _is_ancestor_scope(self, ancestor: str, child: str) -> bool:
        current: str | None = child
        visited: set[str] = set()
        while current is not None:
            if current in visited:
                return False
            visited.add(current)
            if current == ancestor:
                return True
            current = self._scope_parents.get(current)
        return False

    def _require_node(self, object_id: str) -> None:
        if object_id not in self._nodes:
            raise KeyError(f"unknown graph object: {object_id}")

    @staticmethod
    def _issue(code: str, from_ref: str, to_ref: str) -> GraphIssue:
        return GraphIssue(
            code=code,
            message=f"dependency references unknown object: {from_ref} -> {to_ref}",
            object_refs=[from_ref, to_ref],
            severity="error",
        )
