from physics_review.domain.math_ir import MathIRNormalizer, MathIRValidationError, canonical_math_ir


def normalize_math_ir(ir: dict, ir_version: str = "math-ir-v2") -> dict:
    if ir_version != "math-ir-v2":
        raise MathIRValidationError("MATH_IR_UNSUPPORTED_VERSION", ir_version)
    return MathIRNormalizer().normalize(ir)


__all__ = ["MathIRNormalizer", "MathIRValidationError", "canonical_math_ir", "normalize_math_ir"]
