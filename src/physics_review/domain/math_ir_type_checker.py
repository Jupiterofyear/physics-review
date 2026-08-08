from physics_review.domain.math_ir import (
    ExpressionResult,
    MathIRCompiler,
    MathIRTypeChecker,
    MathIRValidationError,
    TypeInfo,
)


def type_check(expression: dict, symbols) -> ExpressionResult:
    return MathIRCompiler().check_expression(expression, symbols)


__all__ = [
    "MathIRCompiler",
    "MathIRTypeChecker",
    "MathIRValidationError",
    "TypeInfo",
    "type_check",
]
