from physics_review.adapters.units_basic import BasicDimensionalBackend


def test_dimensions_must_match_on_both_sides() -> None:
    backend = BasicDimensionalBackend()
    assert (
        backend.verify_equality("EQ-1", "v*t = x", {"v": "L/T", "t": "T", "x": "L"}).status.value
        == "consistent"
    )
    assert (
        backend.verify_equality("EQ-2", "v + t = x", {"v": "L/T", "t": "T", "x": "L"}).status.value
        == "inconsistent"
    )


def test_missing_unit_is_not_treated_as_dimensionless() -> None:
    evidence = BasicDimensionalBackend().verify_equality("EQ-3", "x = 1", {})

    assert evidence.status.value == "incomplete"
