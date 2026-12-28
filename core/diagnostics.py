from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Iterable, Sequence

_MACRO_OPEN_RE = re.compile(r"^\.MACRO\b", re.IGNORECASE)
_REPT_OPEN_RE = re.compile(r"^\.(?:REPT|IRP|IRPC)\b", re.IGNORECASE)
_MACRO_CLOSE_RE = re.compile(r"^\.ENDM\b", re.IGNORECASE)
_REPT_CLOSE_RE = re.compile(r"^\.ENDR\b", re.IGNORECASE)


@dataclass(frozen=True)
class Diagnostic:
    severity: str  # "E" | "W"
    line: int
    code: str
    message: str
    stage: str

    def format_legacy(self) -> str:
        return f"line {self.line}: [{self.severity}] {self.message}"


def check_block_balance(source: str, stage: str = "frontend") -> list[Diagnostic]:
    """Проверяет баланс и вложенность .MACRO/.ENDM и .REPT/.ENDR."""
    stack: list[tuple[str, int, str]] = []
    diags: list[Diagnostic] = []

    for idx, raw_line in enumerate(source.splitlines(), start=1):
        line = raw_line.split(";", 1)[0].strip()
        if not line:
            continue

        if _MACRO_OPEN_RE.match(line):
            parts = line.split()
            name = parts[1] if len(parts) > 1 else "<anon>"
            stack.append(("MACRO", idx, name))
        elif _REPT_OPEN_RE.match(line):
            stack.append(("REPT", idx, ""))
        elif _MACRO_CLOSE_RE.match(line):
            if not stack or stack[-1][0] != "MACRO":
                diags.append(
                    Diagnostic("E", idx, "E_UNEXPECTED_ENDM", "unexpected .ENDM outside .MACRO", stage)
                )
            else:
                stack.pop()
        elif _REPT_CLOSE_RE.match(line):
            if not stack or stack[-1][0] != "REPT":
                diags.append(
                    Diagnostic("E", idx, "E_UNEXPECTED_ENDR", "unexpected .ENDR outside .REPT", stage)
                )
            else:
                stack.pop()

    for kind, line_no, name in reversed(stack):
        if kind == "MACRO":
            diags.append(
                Diagnostic("E", line_no, "E_UNTERMINATED_MACRO", f"unterminated .MACRO {name}", stage)
            )
        else:
            diags.append(
                Diagnostic("E", line_no, "E_UNTERMINATED_REPT", "unterminated .REPT", stage)
            )

    return diags


def format_fail_report(diags: Sequence[Diagnostic], extra_lines: Iterable[str] = ()) -> str:
    lines = ["ASSEMBLE: FAIL"]
    lines.extend(d.format_legacy() for d in diags)
    for item in extra_lines:
        if item and item not in lines:
            lines.append(item)
    return "\n".join(lines)


def check_macro_internal_rept_balance(source: str, stage: str = "macro-def") -> list[Diagnostic]:
    """????????? ?????? .REPT/.ENDR ?????? ??????? ??????????? .MACRO, ???? ??? ???????."""
    diags: list[Diagnostic] = []
    in_macro = False
    macro_name = ""
    rept_depth = 0
    rept_stack: list[int] = []

    for idx, raw_line in enumerate(source.splitlines(), start=1):
        line = raw_line.split(";", 1)[0].strip()
        if not line:
            continue
        upper = line.upper()
        if not in_macro:
            if upper.startswith(".MACRO"):
                parts = line.split()
                macro_name = parts[1] if len(parts) > 1 else "<anon>"
                in_macro = True
                rept_depth = 0
                rept_stack.clear()
        else:
            if upper.startswith(".ENDM") and rept_depth == 0:
                for r_line in reversed(rept_stack):
                    diags.append(
                        Diagnostic(
                            "E",
                            r_line,
                            "E_UNTERMINATED_REPT_IN_MACRO",
                            f"unterminated .REPT inside .MACRO {macro_name}",
                            stage,
                        )
                    )
                in_macro = False
                rept_stack.clear()
            elif upper.startswith((".REPT", ".IRP", ".IRPC")):
                rept_depth += 1
                rept_stack.append(idx)
            elif upper.startswith(".ENDR"):
                if rept_depth == 0:
                    diags.append(
                        Diagnostic(
                            "E",
                            idx,
                            "E_UNEXPECTED_ENDR_IN_MACRO",
                            f"unexpected .ENDR inside .MACRO {macro_name}",
                            stage,
                        )
                    )
                else:
                    rept_depth -= 1
                    rept_stack.pop()

    if in_macro:
        for r_line in reversed(rept_stack):
            diags.append(
                Diagnostic(
                    "E",
                    r_line,
                    "E_UNTERMINATED_REPT_IN_MACRO",
                    f"unterminated .REPT inside .MACRO {macro_name}",
                    stage,
                )
            )
    return diags
