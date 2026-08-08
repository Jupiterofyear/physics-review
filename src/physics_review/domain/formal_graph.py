from collections import defaultdict, deque
from typing import Literal, cast

from physics_review.contracts.formalization import (
    DerivedDependencyEdge,
    DerivedDependencyGraph,
    FormalizationCandidateSet,
)


def derive_dependency_graph(candidate_set: FormalizationCandidateSet) -> DerivedDependencyGraph:
    nodes: set[str] = {block.logic_block_id for block in candidate_set.logic_blocks}
    nodes.update(condition.condition_id for condition in candidate_set.conditions)
    nodes.update(
        formula_id
        for block in candidate_set.logic_blocks
        for formula_id in block.premise_formula_ids
    )
    edges: set[tuple[str, str, str]] = set()
    for block in candidate_set.logic_blocks:
        target = block.logic_block_id
        for formula_id in block.premise_formula_ids:
            edges.add((formula_id, target, "premise"))
        for condition_id in block.condition_ids:
            nodes.add(condition_id)
            edges.add((condition_id, target, "condition"))
        for child_id in block.child_logic_block_ids:
            nodes.add(child_id)
            edges.add((child_id, target, "child"))
        for referenced_id in block.referenced_logic_block_ids:
            nodes.add(referenced_id)
            edges.add((referenced_id, target, "reference"))
    edge_models = [
        DerivedDependencyEdge(
            source_id=source,
            target_id=target,
            relation=cast(Literal["premise", "condition", "child", "reference"], relation),
        )
        for source, target, relation in sorted(edges)
    ]
    incoming: dict[str, set[str]] = defaultdict(set)
    outgoing: dict[str, set[str]] = defaultdict(set)
    for edge in edge_models:
        incoming[edge.target_id].add(edge.source_id)
        outgoing[edge.source_id].add(edge.target_id)
    indegree = {node: len(incoming[node]) for node in nodes}
    queue = deque(sorted(node for node, degree in indegree.items() if degree == 0))
    order: list[str] = []
    while queue:
        node = queue.popleft()
        order.append(node)
        for target in sorted(outgoing[node]):
            indegree[target] -= 1
            if indegree[target] == 0:
                queue.append(target)
    return DerivedDependencyGraph(
        nodes=sorted(nodes),
        edges=edge_models,
        topological_order=order,
    )


class FormalDependencyGraph:
    derive = staticmethod(derive_dependency_graph)


DependencyGraphBuilder = FormalDependencyGraph
