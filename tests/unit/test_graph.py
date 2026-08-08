from physics_review.contracts.review import DependencyEdge
from physics_review.domain.graph import DependencyGraphRules


def edge(
    edge_id: str, source: str, target: str, *, scope: str = "document", relation: str = "depends-on"
) -> DependencyEdge:
    return DependencyEdge(
        id=edge_id,
        from_ref=source,
        to_ref=target,
        relation=relation,
        scope_ref=scope,
        source="human",
    )


def test_graph_computes_ancestors_descendants_and_order() -> None:
    graph = DependencyGraphRules(scope_parents={"document": None})
    report = graph.validate(
        ["A1", "A2", "E1", "A3", "C"],
        [
            edge("E-1", "A1", "E1"),
            edge("E-2", "A2", "E1"),
            edge("E-3", "E1", "C"),
            edge("E-4", "A3", "C"),
        ],
    )

    assert report.valid
    assert graph.ancestors("C") == {"A1", "A2", "E1", "A3"}
    assert graph.descendants("A1") == {"E1", "C"}
    assert graph.topological_order().index("E1") < graph.topological_order().index("C")


def test_graph_rejects_dangling_reference_and_cycle() -> None:
    graph = DependencyGraphRules(scope_parents={"document": None})
    report = graph.validate(
        ["A", "B"],
        [edge("E-1", "A", "B"), edge("E-2", "B", "A"), edge("E-3", "A", "missing")],
    )

    assert not report.valid
    assert {issue.code for issue in report.issues} >= {"GRAPH_DANGLING_TO", "GRAPH_CYCLE"}


def test_graph_rejects_branch_leak_and_incompatible_mix() -> None:
    graph = DependencyGraphRules(
        scope_parents={"document": None, "branch-a": "document", "branch-b": "document"},
        incompatible_scopes=[("branch-a", "branch-b")],
    )
    report = graph.validate(
        ["branch-a", "branch-b", "A", "B", "C"],
        [
            edge("E-1", "A", "C", scope="branch-a"),
            edge("E-2", "B", "C", scope="branch-b"),
        ],
    )

    assert not report.valid
    assert {issue.code for issue in report.issues} >= {
        "GRAPH_BRANCH_LEAK",
        "GRAPH_INCOMPATIBLE_BRANCH_MIX",
    }
