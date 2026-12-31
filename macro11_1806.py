from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Callable


@dataclass
class MacroDef:
    name: str
    params: list[str]
    body: list[str]


@dataclass
class CondFrame:
    active: bool
    parent_active: bool
    seen_else: bool = False
    line_no: int = 0


@dataclass
class AssemblyResult:
    ok: bool
    expanded_source: str
    errors: list[str] = field(default_factory=list)
    symbols: dict[str, int] = field(default_factory=dict)
    core_result: object = None


class Macro11Engine:
    def __init__(
        self,
        *,
        strict_octal: bool = True,
        fail_on_undefined_if: bool = True,
        max_expand_depth: int = 64,
    ) -> None:
        self.strict_octal = strict_octal
        self.fail_on_undefined_if = fail_on_undefined_if
        self.max_expand_depth = max_expand_depth
        self.macros: dict[str, MacroDef] = {}
        self.symbols: dict[str, int] = {}
        self.errors: list[str] = []
        self._gen_counter = 0

    def _strip_comment(self, line: str) -> tuple[str, str]:
        if ";" not in line:
            return line, ""
        code, comment = line.split(";", 1)
        return code, ";" + comment

    def _parse_int(self, token: str, radix: int = 8) -> int:
        t = token.strip()
        sign = -1 if t.startswith("-") else 1
        if t[0:1] in "+-":
            t = t[1:]
        if t.startswith("^D"):
            return sign * int(t[2:], 10)
        if t.startswith("^O"):
            return sign * int(t[2:], 8)
        if t.startswith("^B"):
            return sign * int(t[2:], 2)
        if t.endswith(".") and t[:-1].isdigit():
            return sign * int(t[:-1], 10)
        if self.strict_octal and radix == 8 and re.fullmatch(r"[0-9]+", t):
            if any(ch in "89" for ch in t):
                raise ValueError(f"invalid octal digit in '{token}'")
            return sign * int(t, 8)
        return sign * int(t, radix)

    def _eval_expr(self, expr: str, radix: int = 8) -> tuple[int | None, str | None]:
        expr = expr.strip()
        if not expr:
            return 0, None

        def repl(m: re.Match[str]) -> str:
            tok = m.group(0)
            if tok.upper() == "DOT" or tok == ".":
                return str(self.symbols.get(".", 0))
            if re.fullmatch(r"\^?[A-Za-z0-9_.]+", tok):
                if tok.startswith("^") or tok[0].isdigit():
                    return str(self._parse_int(tok, radix))
                key = tok.upper()
                if key in self.symbols:
                    return str(self.symbols[key])
                raise KeyError(tok)
            return tok

        try:
            py_expr = re.sub(r"\^[A-Za-z0-9_]+|[A-Za-z_.$][A-Za-z0-9_.$]*|\d+\.?|\.", repl, expr)
            val = eval(py_expr, {"__builtins__": {}}, {})
            return int(val), None
        except KeyError as exc:
            return None, f"undefined symbol '{exc.args[0]}'"
        except Exception as exc:
            return None, str(exc)

    def expand(self, source: str) -> str:
        # __DELEGATE_EXPAND_V2__
        self.macros.clear()
        self.symbols.clear()
        self.errors.clear()
        self._gen_counter = 0
        try:
            from core.pipeline_1806 import expand_macros_v2
            expanded, errs = expand_macros_v2(source)
            if errs:
                self.errors.extend(errs)
            return expanded
        except Exception:
            pass
    def _expand_legacy(self, source: str) -> str:
        self.macros.clear()
        self.symbols.clear()
        self.errors.clear()
        self._gen_counter = 0

        lines = source.lstrip("\ufeff").replace("\r\n", "\n").splitlines()
        out: list[str] = []
        cond_stack: list[CondFrame] = []
        radix = 8

        i = 0
        while i < len(lines):
            line_no = i + 1
            raw = lines[i]
            code, comment = self._strip_comment(raw)
            stripped = code.strip()
            upper = stripped.upper()

            def is_active() -> bool:
                return all(f.active for f in cond_stack)

            if upper.startswith((".IF", ".IFEQ", ".IFNE", ".IFDEF", ".IFNDEF")):
                parts = stripped.split(None, 1)
                kw = parts[0].upper()
                arg = parts[1].strip() if len(parts) > 1 else ""
                parent_ok = is_active()

                if kw in (".IFDEF", ".IFNDEF"):
                    exists = arg.upper() in self.symbols
                    cond = (not exists) if kw == ".IFNDEF" else exists
                    cond_stack.append(CondFrame(parent_ok and cond, parent_ok, False, line_no))
                else:
                    if not parent_ok:
                        cond_stack.append(CondFrame(False, False, False, line_no))
                    else:
                        val, err = self._eval_expr(arg, radix)
                        if err:
                            msg = f"line {line_no}: {err} in {kw}"
                            self.errors.append(msg)
                            if self.fail_on_undefined_if:
                                cond_stack.append(CondFrame(False, parent_ok, False, line_no))
                                i += 1
                                continue
                            val = 0
                        if kw == ".IFEQ":
                            cond = val == 0
                        elif kw == ".IFNE":
                            cond = val != 0
                        else:
                            cond = val != 0
                        cond_stack.append(CondFrame(parent_ok and cond, parent_ok, False, line_no))
                i += 1
                continue

            if upper.startswith(".ELSE"):
                if not cond_stack:
                    self.errors.append(f"line {line_no}: .ELSE without matching .IF")
                else:
                    top = cond_stack[-1]
                    if top.seen_else:
                        self.errors.append(f"line {line_no}: duplicate .ELSE")
                    top.seen_else = True
                    top.active = top.parent_active and (not top.active)
                i += 1
                continue

            if upper.startswith(".ENDC"):
                if not cond_stack:
                    self.errors.append(f"line {line_no}: .ENDC without matching .IF")
                else:
                    cond_stack.pop()
                i += 1
                continue

            if not is_active():
                i += 1
                continue

            m_macro = re.match(r"^\.MACRO\s+([A-Za-z_.$][A-Za-z0-9_.$]*)(?:\s+(.*))?$", stripped, re.I)
            if m_macro:
                name = m_macro.group(1).upper()
                raw_params = m_macro.group(2) or ""
                params = [p.strip().upper() for p in re.split(r"[,\s]+", raw_params) if p.strip()]
                body: list[str] = []
                i += 1
                depth = 1
                while i < len(lines) and depth > 0:
                    b_code, _ = self._strip_comment(lines[i])
                    b_up = b_code.strip().upper()
                    if b_up.startswith(".MACRO"):
                        depth += 1
                    elif b_up.startswith(".ENDM"):
                        depth -= 1
                        if depth == 0:
                            break
                    body.append(lines[i])
                    i += 1
                if depth != 0:
                    self.errors.append(f"line {line_no}: unterminated .MACRO {name}")
                else:
                    self.macros[name] = MacroDef(name=name, params=params, body=body)
                i += 1
                continue

            m_equ = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)\s*=\s*(.+)$", stripped)
            if m_equ:
                sym = m_equ.group(1).upper()
                val, err = self._eval_expr(m_equ.group(2), radix)
                if err:
                    self.errors.append(f"line {line_no}: {err}")
                else:
                    self.symbols[sym] = int(val)
                out.append(raw)
                i += 1
                continue

            label_prefix = ""
            rest = stripped
            m_lbl = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*:)\s*(.*)$", stripped)
            if m_lbl:
                label_prefix = m_lbl.group(1) + " "
                rest = m_lbl.group(2).strip()

            if rest:
                parts = rest.split(None, 1)
                op = parts[0].upper()
                if op in self.macros:
                    macro = self.macros[op]
                    arg_str = parts[1] if len(parts) > 1 else ""
                    args = [a.strip() for a in arg_str.split(",")] if arg_str.strip() else []
                    if len(args) > len(macro.params):
                        self.errors.append(
                            f"line {line_no}: macro {op} expects at most {len(macro.params)} args, got {len(args)}"
                        )
                    expanded_body = self._expand_macro_body(macro, args)
                    if label_prefix:
                        out.append(label_prefix + (comment if comment else ""))
                    out.extend(expanded_body)
                    i += 1
                    continue

            out.append(raw)
            i += 1

        for frame in cond_stack:
            self.errors.append(f"line {frame.line_no}: unterminated .IF block")

        return "\n".join(out)

    def _expand_macro_body(self, macro: MacroDef, args: list[str]) -> list[str]:
        self._gen_counter += 1
        gen_tag = f"{self._gen_counter:03d}"
        mapping = {p: args[idx] if idx < len(args) else "" for idx, p in enumerate(macro.params)}
        result: list[str] = []

        for raw in macro.body:
            line = raw
            line = re.sub(r"\b(\d+)\$", rf"\1${gen_tag}", line)
            for param, val in mapping.items():
                line = re.sub(rf"\\{re.escape(param)}\b", val, line, flags=re.I)
                line = re.sub(rf"'{re.escape(param)}'", val, line, flags=re.I)
            result.append(line)

        return result

    def assemble(self, source: str, core_assemble: Callable[[str], object]) -> AssemblyResult:
        expanded = self._expand_legacy(source) if False else self.expand(source)
        if self.errors:
            return AssemblyResult(
                ok=False,
                expanded_source=expanded,
                errors=list(self.errors),
                symbols=dict(self.symbols),
                core_result=None,
            )
        core_res = core_assemble(expanded)
        ok = bool(core_res[0]) if isinstance(core_res, (tuple, list)) and core_res else True
        return AssemblyResult(
            ok=ok,
            expanded_source=expanded,
            errors=list(self.errors),
            symbols=dict(self.symbols),
            core_result=core_res,
        )
