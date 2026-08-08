from physics_review.domain.math_ir import (
    DimensionChecker,
    ExpressionResult,
    MathIRCompiler,
    MathIRValidationError,
)


def check_dimensions(expression: dict, symbols) -> ExpressionResult:
    return MathIRCompiler().check_expression(expression, symbols)


__all__ = ["DimensionChecker", "MathIRValidationError", "check_dimensions"]
