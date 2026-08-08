import re
from collections.abc import Sequence

from sympy import Symbol
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)
from sympy.printing.repr import srepr

from physics_review.contracts.common import ReviewStatus
from physics_review.contracts.document import FormulaRecord
from physics_review.contracts.math import ParsedExpression, ParseDiagnostic, SymbolDeclaration


class RestrictedLatexParser:
    _TRANSFORMATIONS = standard_transformations + (
        convert_xor,
        implicit_multiplication_application,
    )
    _SUPPORTED_COMMANDS = {
        "alpha",
        "beta",
        "chi",
        "cdot",
        "Delta",
        "delta",
        "epsilon",
        "eta",
        "equiv",
        "gamma",
        "Gamma",
        "geq",
        "gg",
        "in",
        "kappa",
        "lambda",
        "Lambda",
        "leq",
        "ll",
        "mu",
        "nu",
        "omega",
        "Omega",
        "phi",
        "Phi",
        "pi",
        "Pi",
        "propto",
        "times",
        "frac",
        "sqrt",
        "left",
        "right",
        "sin",
        "cos",
        "tan",
        "exp",
        "log",
        "ln",
        "lim",
        "sum",
        "sigma",
        "Sigma",
        "simeq",
        "sim",
        "rho",
        "tau",
        "theta",
        "Theta",
        "upsilon",
        "xi",
        "Xi",
        "zeta",
        "boxed",
        "mathbf",
        "mathrm",
        "mathit",
        "mathbb",
        "boldsymbol",
        "rm",
        "le",
        "ge",
        "neq",
        "pm",
        "infty",
        "operatorname",
    }
    _FUNCTIONS = {"sin", "cos", "tan", "exp", "log", "ln", "sqrt"}
    _GREEK_NAMES = {
        "alpha",
        "beta",
        "chi",
        "delta",
        "epsilon",
        "eta",
        "gamma",
        "kappa",
        "lambda",
        "mu",
        "nu",
        "omega",
        "phi",
        "pi",
        "rho",
        "sigma",
        "tau",
        "theta",
        "upsilon",
        "xi",
        "zeta",
        "Delta",
        "Gamma",
        "Lambda",
        "Omega",
        "Phi",
        "Pi",
        "Sigma",
        "Theta",
        "Xi",
    }
    _COMMAND_RE = re.compile(r"\\([A-Za-z]+)")
    _IDENTIFIER_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

    def parse(
        self,
        formula: FormulaRecord,
        symbol_table: Sequence[SymbolDeclaration],
    ) -> ParsedExpression:
        declarations = {item.name: item for item in symbol_table}
        diagnostics: list[ParseDiagnostic] = []
        try:
            expression = self._translate(formula.latex_raw)
        except ValueError as exc:
            diagnostics.append(self._diagnostic("PARSE_UNSUPPORTED", str(exc), formula))
            return ParsedExpression(
                formula_id=formula.id,
                expression_text=None,
                free_symbols=[],
                declarations=list(symbol_table),
                status=ReviewStatus.unsupported,
                diagnostics=diagnostics,
                source_span=formula.span,
            )

        names = self._names_in(expression)
        local_dict = self._build_local_dict(names, declarations)
        try:
            parsed = parse_expr(
                expression,
                local_dict=local_dict,
                transformations=self._TRANSFORMATIONS,
                evaluate=False,
            )
        except Exception as exc:
            diagnostics.append(
                self._diagnostic("PARSE_AMBIGUOUS", f"cannot parse expression: {exc}", formula)
            )
            return ParsedExpression(
                formula_id=formula.id,
                expression_text=None,
                free_symbols=sorted(names),
                declarations=self._output_declarations(sorted(names), declarations),
                status=ReviewStatus.ambiguous,
                diagnostics=diagnostics,
                source_span=formula.span,
            )

        if not hasattr(parsed, "free_symbols"):
            diagnostics.append(
                self._diagnostic(
                    "PARSE_UNSUPPORTED",
                    "comma-separated or multi-expression input is not a single supported expression",
                    formula,
                )
            )
            return ParsedExpression(
                formula_id=formula.id,
                expression_text=None,
                free_symbols=[],
                declarations=list(symbol_table),
                status=ReviewStatus.unsupported,
                diagnostics=diagnostics,
                source_span=formula.span,
            )

        free_symbols = sorted(symbol.name for symbol in parsed.free_symbols)
        for name in free_symbols:
            if name not in declarations:
                diagnostics.append(
                    self._diagnostic(
                        "PARSE_UNDECLARED_SYMBOL",
                        f"symbol {name!r} has no declaration in the supplied context",
                        formula,
                    )
                )
        status = ReviewStatus.incomplete if diagnostics else ReviewStatus.unverified
        return ParsedExpression(
            formula_id=formula.id,
            expression_text=srepr(parsed),
            free_symbols=free_symbols,
            declarations=self._output_declarations(free_symbols, declarations),
            status=status,
            diagnostics=diagnostics,
            source_span=formula.span,
        )

    def _translate(self, raw: str) -> str:
        expression = self._strip_delimiters(raw.strip())
        expression = self._strip_simple_environment(expression)
        if "\\begin{" in expression or "\\end{" in expression:
            raise ValueError("aligned and multi-line environments are not supported by this parser")
        commands = set(self._COMMAND_RE.findall(expression))
        unknown = sorted(command for command in commands if command not in self._SUPPORTED_COMMANDS)
        if unknown:
            raise ValueError(
                f"unsupported LaTeX command(s): {', '.join('\\' + item for item in unknown)}"
            )
        expression = self._replace_frac(expression)
        expression = self._replace_sqrt(expression)
        expression = self._replace_wrapped_commands(expression)
        expression = self._normalize_indexed_symbols(expression)
        expression = re.sub(r"([A-Za-z]+)_\{([^{}]+)\}", self._subscript_replacement, expression)
        expression = re.sub(r"([A-Za-z]+)_([A-Za-z0-9]+)", self._subscript_replacement, expression)
        expression = expression.replace(r"\cdot", "*").replace(r"\times", "*")
        expression = expression.replace(r"\left", "").replace(r"\right", "")
        expression = expression.replace(r"\ln", "ln").replace(r"\log", "log")
        expression = expression.replace(r"\sin", "sin").replace(r"\cos", "cos")
        expression = expression.replace(r"\tan", "tan").replace(r"\exp", "exp")
        expression = expression.replace(r"\sqrt", "sqrt")
        expression = expression.replace(r"\le", "<=").replace(r"\ge", ">=")
        expression = expression.replace(r"\neq", "!=").replace(r"\infty", "oo")
        expression = expression.replace(r"\pm", "+/-")
        expression = expression.replace(r"\equiv", "=")
        expression = expression.replace(r"\simeq", "=").replace(r"\sim", "=")
        expression = expression.replace(r"\gg", ">").replace(r"\ll", "<")
        expression = self._replace_top_level_equals(expression)
        expression = re.sub(r"\\[,;!]", " ", expression)
        expression = expression.replace("{", "(").replace("}", ")")
        expression = expression.replace("^", "**")
        expression = re.sub(r"([.,;])\s*(?=[)\]])", "", expression)
        expression = re.sub(r"[.,;]\s*$", "", expression)
        if not expression.strip():
            raise ValueError("empty expression")
        if "\\" in expression:
            raise ValueError("unsupported LaTeX syntax remains after translation")
        return expression

    @staticmethod
    def _strip_delimiters(expression: str) -> str:
        if expression.startswith("$$") and expression.endswith("$$"):
            return expression[2:-2].strip()
        if expression.startswith("$") and expression.endswith("$"):
            return expression[1:-1].strip()
        if expression.startswith(r"\(") and expression.endswith(r"\)"):
            return expression[2:-2].strip()
        if expression.startswith(r"\[") and expression.endswith(r"\]"):
            return expression[2:-2].strip()
        return expression

    @staticmethod
    def _strip_simple_environment(expression: str) -> str:
        match = re.fullmatch(
            r"\\begin\{(equation\*?|displaymath)\}(.*)\\end\{\1\}",
            expression,
            flags=re.DOTALL,
        )
        return match.group(2).strip() if match else expression

    def _replace_frac(self, expression: str) -> str:
        while r"\frac" in expression:
            start = expression.rfind(r"\frac")
            cursor = start + len(r"\frac")
            numerator, cursor = self._read_group(expression, cursor)
            denominator, cursor = self._read_group(expression, cursor)
            replacement = f"(({self._replace_frac(numerator)})/({self._replace_frac(denominator)}))"
            expression = expression[:start] + replacement + expression[cursor:]
        return expression

    @staticmethod
    def _replace_sqrt(expression: str) -> str:
        while r"\sqrt" in expression:
            start = expression.rfind(r"\sqrt")
            cursor = start + len(r"\sqrt")
            if cursor < len(expression) and expression[cursor] == "[":
                _, cursor = RestrictedLatexParser._read_group(expression, cursor)
            if cursor < len(expression) and expression[cursor] in "{(":
                content, cursor = RestrictedLatexParser._read_group(expression, cursor)
            else:
                token_match = re.match(r"(?:[A-Za-z]+|\d+(?:\.\d+)?)", expression[cursor:])
                if token_match is None:
                    raise ValueError("expected a square-root argument")
                content = token_match.group(0)
                cursor += len(content)
            expression = expression[:start] + f"sqrt({content})" + expression[cursor:]
        return expression

    def _replace_wrapped_commands(self, expression: str) -> str:
        wrappers = {
            r"\boxed": "",
            r"\mathrm": "",
            r"\mathit": "",
            r"\mathbf": "",
            r"\mathbb": "",
            r"\boldsymbol": "",
            r"\operatorname": "",
        }
        for command, replacement in wrappers.items():
            while command in expression:
                start = expression.rfind(command)
                content, cursor = self._read_group(expression, start + len(command))
                expression = expression[:start] + replacement + content + expression[cursor:]
        while r"\rm" in expression:
            expression = expression.replace(r"\rm", "")
        for command in self._GREEK_NAMES:
            expression = expression.replace("\\" + command, f" {command} ")
        return expression

    @staticmethod
    def _normalize_indexed_symbols(expression: str) -> str:
        pattern = re.compile(r"(?P<base>[A-Za-z]+)(?P<indices>(?:_[{][^{}]+[}]|_[A-Za-z0-9]+)+)")

        def replace(match: re.Match[str]) -> str:
            base = match.group("base")
            indices = match.group("indices")
            parts = [base]
            for item in re.findall(r"_\{([^{}]+)\}|_([A-Za-z0-9]+)", indices):
                value = item[0] or item[1]
                parts.extend(re.findall(r"[A-Za-z0-9]+", value))
            return "_".join(parts)

        return pattern.sub(replace, expression)

    @staticmethod
    def _read_group(expression: str, cursor: int) -> tuple[str, int]:
        while cursor < len(expression) and expression[cursor].isspace():
            cursor += 1
        if cursor >= len(expression) or expression[cursor] not in "{(":
            raise ValueError("expected a braced group")
        opening = expression[cursor]
        closing = "}" if opening == "{" else ")"
        depth = 1
        end = cursor + 1
        while end < len(expression) and depth:
            if expression[end] == opening:
                depth += 1
            elif expression[end] == closing:
                depth -= 1
            end += 1
        if depth:
            raise ValueError("unclosed braced group")
        return expression[cursor + 1 : end - 1], end

    @staticmethod
    def _subscript_replacement(match: re.Match[str]) -> str:
        base = match.group(1)
        subscript = match.group(2)
        return f"{base}_{re.sub(r'[^A-Za-z0-9]+', '_', subscript)}"

    @staticmethod
    def _replace_top_level_equals(expression: str) -> str:
        depth = 0
        for index, character in enumerate(expression):
            if character in "([":
                depth += 1
            elif character in ")]":
                depth -= 1
            elif (
                character == "="
                and depth == 0
                and not (index > 0 and expression[index - 1] in "<>!=")
                and not (index + 1 < len(expression) and expression[index + 1] == "=")
            ):
                return f"Eq({expression[:index]}, {expression[index + 1 :]})"
        return expression

    def _names_in(self, expression: str) -> set[str]:
        names = set(self._IDENTIFIER_RE.findall(expression))
        names -= self._FUNCTIONS | {"Eq", "Derivative", "Integral", "oo", "pi", "E"}
        names -= {"True", "False"}
        return names

    @staticmethod
    def _build_local_dict(
        names: set[str], declarations: dict[str, SymbolDeclaration]
    ) -> dict[str, object]:
        local: dict[str, object] = {name: Symbol(name) for name in names}
        local.update({name: Symbol(name) for name in declarations if name in names})
        return local

    @staticmethod
    def _output_declarations(
        names: Sequence[str],
        declarations: dict[str, SymbolDeclaration],
    ) -> list[SymbolDeclaration]:
        return [declarations.get(name, SymbolDeclaration(name=name)) for name in sorted(names)]

    @staticmethod
    def _diagnostic(code: str, message: str, formula: FormulaRecord) -> ParseDiagnostic:
        return ParseDiagnostic(code=code, message=message, span=formula.span, severity="error")
