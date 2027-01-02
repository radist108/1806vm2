from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path


REGS: dict[str, int] = {
    "R0": 0, "R1": 1, "R2": 2, "R3": 3,
    "R4": 4, "R5": 5, "SP": 6, "R6": 6,
    "PC": 7, "R7": 7,
}

BRANCH_OPS: dict[str, int] = {
    "BR": 0o000400,
    "BNE": 0o001000,
    "BEQ": 0o001400,
    "BGE": 0o002000,
    "BLT": 0o002400,
    "BGT": 0o003000,
    "BLE": 0o003400,
    "BPL": 0o100000,
    "BMI": 0o100400,
    "BHI": 0o101000,
    "BLOS": 0o101400,
    "BVC": 0o102000,
    "BVS": 0o102400,
    "BHIS": 0o103000, "BCC": 0o103000,
    "BLO": 0o103400, "BCS": 0o103400,
}

OPS_0: dict[str, int] = {
    "HALT": 0o000000,
    "WAIT": 0o000001,
    "RTI": 0o000002,
    "BPT": 0o000003,
    "IOT": 0o000004,
    "RESET": 0o000005,
    "RTT": 0o000006,
    "RTS": 0o000200,
    "NOP": 0o000240,
    "CLC": 0o000241, "CLV": 0o000242, "CLZ": 0o000244, "CLN": 0o000250, "CCC": 0o000257,
    "SEC": 0o000261, "SEV": 0o000262, "SEZ": 0o000264, "SEN": 0o000270, "SCC": 0o000277,
}

OPS_1: dict[str, int] = {
    "JMP": 0o000100,
    "SWAB": 0o000300,
    "CLR": 0o005000, "CLRB": 0o105000,
    "COM": 0o005100, "COMB": 0o105100,
    "INC": 0o005200, "INCB": 0o105200,
    "DEC": 0o005300, "DECB": 0o105300,
    "NEG": 0o005400, "NEGB": 0o105400,
    "ADC": 0o005500, "ADCB": 0o105500,
    "SBC": 0o005600, "SBCB": 0o105600,
    "TST": 0o005700, "TSTB": 0o105700,
    "ROR": 0o006000, "RORB": 0o106000,
    "ROL": 0o006100, "ROLB": 0o106100,
    "ASR": 0o006200, "ASRB": 0o106200,
    "ASL": 0o006300, "ASLB": 0o106300,
    "SXT": 0o006700,
    "MTPS": 0o106400,
    "MFPS": 0o106700,
}

OPS_2: dict[str, int] = {
    "MOV": 0o010000, "MOVB": 0o110000,
    "CMP": 0o020000, "CMPB": 0o120000,
    "BIT": 0o030000, "BITB": 0o130000,
    "BIC": 0o040000, "BICB": 0o140000,
    "BIS": 0o050000, "BISB": 0o150000,
    "ADD": 0o060000,
    "SUB": 0o160000,
}

EIS_OPS: dict[str, int] = {
    "MUL": 0o070000,
    "DIV": 0o071000,
    "ASH": 0o072000,
    "ASHC": 0o073000,
}

BYTE_OPS = {
    "MOVB", "CMPB", "BITB", "BICB", "BISB",
    "CLRB", "COMB", "INCB", "DECB", "NEGB", "ADCB", "SBCB", "TSTB",
    "RORB", "ROLB", "ASRB", "ASLB", "MTPS", "MFPS",
}

RAD50_CHARS = " ABCDEFGHIJKLMNOPQRSTUVWXYZ$. 0123456789"


@dataclass
class DiagError:
    file: str
    line: int
    col: int
    flag: str
    message: str
    severity: str = "error"


@dataclass
class SectionState:
    name: str = ".TEXT"
    kind: str = "CSECT"
    attrs: set[str] = field(default_factory=lambda: {"REL", "RW"})
    pc: int = 0
    bytes_map: dict[int, int] = field(default_factory=dict)


@dataclass
class MacroDef:
    name: str
    params: list[tuple[str, str | None]]
    body: list[tuple[str, int]]


@dataclass
class AssembleResult:
    words: list[tuple[int, int]]
    bytes_map: dict[int, int]
    symbols: dict[str, int]
    globals: set[str]
    weaks: set[str]
    entry: int
    errors: list[DiagError]
    listing: list[str]
    section_spans: list[tuple[int, int, str]] = ()


class ExprError(Exception):
    def __init__(self, flag: str, message: str):
        super().__init__(message)
        self.flag = flag
        self.message = message


def parse_num(token: str, radix: int = 8) -> int:
    s = token.strip().upper()
    if not s:
        raise ValueError("empty number")
    sign = -1 if s.startswith("-") else 1
    if s[0] in "+-":
        s = s[1:]
    if not s:
        raise ValueError("missing digits")

    try:
        if s.startswith("^B"):
            val = int(s[2:], 2)
        elif s.startswith("^D"):
            val = int(s[2:], 10)
        elif s.startswith("^O"):
            val = int(s[2:], 8)
        elif s.startswith(("^X", "^H")):
            val = int(s[2:], 16)
        elif s.startswith("0X"):
            val = int(s[2:], 16)
        elif s.startswith("0O"):
            val = int(s[2:], 8)
        elif s.endswith(".") and s[:-1].isdigit():
            val = int(s[:-1], 10)
        else:
            val = int(s, radix)
    except ValueError as exc:
        raise ExprError("E", f"undefined symbol: {s}") from exc
    return (sign * val) & 0xFFFF


def rad50_encode(text: str) -> list[int]:
    chars = [c.upper() for c in text]
    while len(chars) % 3 != 0:
        chars.append(" ")
    out: list[int] = []
    for i in range(0, len(chars), 3):
        vals = [max(0, RAD50_CHARS.find(ch)) for ch in chars[i:i + 3]]
        out.append(((vals[0] * 40 + vals[1]) * 40 + vals[2]) & 0xFFFF)
    return out


class ExprParser:
    def __init__(self, text: str, syms: dict[str, int], radix: int, dot: int, allow_undef: bool):
        self.tokens = self._tokenize(text)
        self.pos = 0
        self.syms = syms
        self.radix = radix
        self.dot = dot
        self.allow_undef = allow_undef
        self.had_undef = False

    _TOKEN_RE = re.compile(
        r"\s*(\^R[0-9]+#(?:[0-9A-Fa-f._]+)|\^R|\^C|\^B[01]+|\^D[0-9]+|\^O[0-7]+|\^[XH][0-9A-Fa-f]+|0[xXoO][0-9A-Fa-f]+|"
        r"&&|\|\||<<|>>|::|[A-Za-z.$_][A-Za-z0-9.$_]*|[0-9]+\$|[0-9]+[A-Za-z0-9.]*|[()+\-*/&!^%~])"
    )

    @classmethod
    def _tokenize(cls, text: str) -> list[str]:
        out: list[str] = []
        idx = 0
        n = len(text)
        while idx < n:
            m = cls._TOKEN_RE.match(text, idx)
            if not m:
                raise ExprError("E", f"недопустимый токен в выражении '{text[idx:]}'")
            out.append(m.group(1).upper())
            idx = m.end()
        return out

    def _peek(self) -> str | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def _consume(self) -> str:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def parse(self) -> tuple[int, bool]:
        if not self.tokens:
            raise ExprError("E", "пустое выражение")
        val = self._parse_or()
        if self._peek() is not None:
            raise ExprError("E", f"лишний токен '{self._peek()}' в выражении")
        return val & 0xFFFF, self.had_undef

    def _parse_or(self) -> int:
        val = self._parse_xor()
        while self._peek() in ("!", "||"):
            op = self._consume()
            rhs = self._parse_xor()
            val = (val | rhs) if op == "!" else int(bool(val or rhs))
        return val

    def _parse_xor(self) -> int:
        val = self._parse_and()
        while self._peek() == "^":
            self._consume()
            rhs = self._parse_and()
            val ^= rhs
        return val

    def _parse_and(self) -> int:
        val = self._parse_shift()
        while self._peek() in ("&", "&&"):
            op = self._consume()
            rhs = self._parse_shift()
            val = (val & rhs) if op == "&" else int(bool(val and rhs))
        return val

    def _parse_shift(self) -> int:
        val = self._parse_add()
        while self._peek() in ("<<", ">>"):
            op = self._consume()
            rhs = self._parse_add()
            shift = rhs & 0x1F
            if op == "<<":
                val = (val << shift) & 0xFFFF
            else:
                signed = val - 0x10000 if (val & 0x8000) else val
                val = (signed >> shift) & 0xFFFF
        return val

    def _parse_add(self) -> int:
        val = self._parse_mul()
        while self._peek() in ("+", "-"):
            op = self._consume()
            rhs = self._parse_mul()
            val = (val + rhs) if op == "+" else (val - rhs)
        return val & 0xFFFF

    def _parse_mul(self) -> int:
        val = self._parse_unary()
        while self._peek() in ("*", "/"):
            op = self._consume()
            rhs = self._parse_unary()
            if op == "*":
                val = (val * rhs) & 0xFFFF
            else:
                if rhs == 0:
                    raise ExprError("E", "деление на ноль")
                s_lhs = val - 0x10000 if (val & 0x8000) else val
                s_rhs = rhs - 0x10000 if (rhs & 0x8000) else rhs
                val = int(s_lhs / s_rhs) & 0xFFFF
        return val

    def _parse_unary(self) -> int:
        tok = self._peek()
        if tok == "-":
            self._consume()
            return (-self._parse_unary()) & 0xFFFF
        if tok == "+":
            self._consume()
            return self._parse_unary() & 0xFFFF
        if tok in ("^C", "~"):
            self._consume()
            return (~self._parse_unary()) & 0xFFFF
        # --- ^R<base>#<digits> fused token ---
        if tok.startswith("^R") and "#" in tok:
            self._consume()
            body = tok[2:]
            base_str, digits = body.split("#", 1)
            if not base_str.isdigit() or not digits:
                raise ExprError("E", f"invalid radix literal: {tok}")
            base = int(base_str, 10)
            if base not in (16, 10, 8, 2):
                raise ExprError("R", f"unsupported radix ^R{base}")
            digits_clean = digits.replace("_", "")
            try:
                return int(digits_clean, base) & 0xFFFF
            except ValueError as exc:
                raise ExprError("E", f"invalid digit for radix ^R{base}: {digits}") from exc
        if tok == "^R":
            self._consume()
            radix_tok = self._peek()
            if radix_tok is None:
                raise ExprError("E", "missing radix specifier after ^R")
            m = re.match(r"^(16|10|8|2)([A-Za-z0-9._#]+)?$", radix_tok)
            if m:
                new_radix = int(m.group(1), 10)
                tail = m.group(2) or ""
                self._consume()
            else:
                m_bad = re.match(r"^([0-9]+)([A-Za-z0-9._#]+)?$", radix_tok)
                if not m_bad:
                    raise ExprError("E", f"invalid radix specifier after ^R: {radix_tok}")
                bad_radix = int(m_bad.group(1), 10)
                raise ExprError("R", f"unsupported radix ^R{bad_radix}")

            if tail.startswith("#"):
                tail = tail[1:]
            else:
                if self._peek() != "#":
                    raise ExprError("E", f"expected '#' separator after ^R{new_radix}")
                self._consume()

            if tail:
                self.tokens[self.pos:self.pos] = self._tokenize(tail)
            if self._peek() is None:
                raise ExprError("E", f"missing operand after ^R{new_radix}#")

            old_radix = self.radix
            self.radix = new_radix
            try:
                return self._parse_unary()
            finally:
                self.radix = old_radix

        if tok == "%":
            self._consume()
            reg_tok = self._peek()
            if reg_tok and reg_tok.isdigit():
                n = int(self._consume())
                if n > 7:
                    raise ExprError("R", f"недопустимый регистр %{n}")
                return n
            raise ExprError("E", "ожидался номер регистра после %")
        return self._parse_primary()

    def _parse_primary(self) -> int:
        tok = self._peek()
        if tok is None:
            raise ExprError("E", "неожиданный конец выражения")
        if tok == "(":
            self._consume()
            val = self._parse_or()
            if self._peek() != ")":
                raise ExprError("E", "незакрытая скобка '('")
            self._consume()
            return val
        self._consume()
        if tok == ".":
            return self.dot & 0xFFFF
        if tok in REGS:
            return REGS[tok]
        if tok in self.syms:
            return self.syms[tok] & 0xFFFF
        try:
            return parse_num(tok, self.radix)
        except ValueError:
            if self.allow_undef:
                self.had_undef = True
                return 0
            raise ExprError("U", f"неопределённый символ '{tok}'")


def eval_expr(expr: str, syms: dict[str, int], radix: int, dot: int = 0, allow_undef: bool = False) -> tuple[int, bool]:
    return ExprParser(expr, syms, radix, dot, allow_undef).parse()


def split_operands(text: str) -> list[str]:
    ops: list[str] = []
    buf: list[str] = []
    angle = 0
    paren = 0
    quote: str | None = None
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "^" and i + 1 < len(text):
            buf.append(ch)
            buf.append(text[i + 1])
            i += 2
            continue
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ('"', "'") and not (ch == "'" and (not buf or buf[-1].isalnum() or buf[-1] == "_")):
            quote = ch
            buf.append(ch)
        elif ch == "<":
            angle += 1
            buf.append(ch)
        elif ch == ">":
            angle = max(0, angle - 1)
            buf.append(ch)
        elif ch == "(":
            paren += 1
            buf.append(ch)
        elif ch == ")":
            paren = max(0, paren - 1)
            buf.append(ch)
        elif ch == "," and angle == 0 and paren == 0:
            ops.append("".join(buf).strip())
            buf.clear()
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail or ops:
        ops.append(tail)
    return ops


def strip_comment(line: str) -> str:
    quote: str | None = None
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == "^" and i + 1 < len(line):
            i += 2
            continue
        if quote:
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch == '"':
            quote = ch
        elif ch == ";":
            return line[:i]
        i += 1
    return line


def _add_diag(errors: list[DiagError], file: str, line: int, col: int, flag: str, message: str, severity: str = "error") -> None:
    for err in errors:
        if err.file == file and err.line == line and err.flag == flag:
            return
    errors.append(DiagError(file=file, line=line, col=col, flag=flag, message=message, severity=severity))


def _suppress_cascades(errors: list[DiagError]) -> list[DiagError]:
    by_line: dict[tuple[str, int], set[str]] = {}
    for e in errors:
        by_line.setdefault((e.file, e.line), set()).add(e.flag)
    out: list[DiagError] = []
    for e in errors:
        flags = by_line.get((e.file, e.line), set())
        if e.flag == "U" and ("R" in flags or "E" in flags):
            continue
        out.append(e)
    return out


def _expand_lines(
    raw_lines: list[tuple[str, int, str]],
    base_dir: Path,
    search_paths: list[Path],
    max_include_depth: int,
    max_macro_depth: int,
    max_rept_iters: int,
    errors: list[DiagError],
) -> list[tuple[str, int, str]]:
    macros: dict[str, MacroDef] = {}
    macro_gen_counter = 30000
    out: list[tuple[str, int, str]] = []

    def expand_stream(stream: list[tuple[str, int, str]], inc_stack: set[Path], inc_depth: int, macro_depth: int, macro_args: dict[str, str] | None = None, mexit_flag: list[bool] | None = None) -> None:
        nonlocal macro_gen_counter
        i = 0
        n = len(stream)
        cond_stack: list[tuple[bool, bool]] = []

        def is_active() -> bool:
            return all(active for active, _ in cond_stack)

        while i < n:
            file, ln, raw = stream[i]
            line = strip_comment(raw).rstrip()
            stripped = line.strip()
            upper = stripped.upper()

            if upper.startswith(".ENDM"):
                _add_diag(errors, file, ln, 1, "E", "неожиданный .ENDM")
                i += 1
                continue
            if upper.startswith(".ENDR"):
                _add_diag(errors, file, ln, 1, "E", "неожиданный .ENDR")
                i += 1
                continue


            if upper.startswith(".IF ") or upper.startswith(".IIF "):
                if upper.startswith(".IIF "):
                    if is_active():
                        rest = stripped[4:].strip()
                        parts = [p.strip() for p in rest.split(",", 3)]
                        if len(parts) >= 3 and _eval_cond(parts[0], parts[1], parts[2] if len(parts) == 4 else "", {}):
                            stmt = parts[3] if len(parts) == 4 else parts[2]
                            expand_stream([(file, ln, stmt)], inc_stack, inc_depth, macro_depth, macro_args, mexit_flag)
                            if mexit_flag and mexit_flag[0]:
                                return
                    i += 1
                    continue
                parts = [p.strip() for p in stripped[3:].split(",")]
                cond_ok = _eval_cond(parts[0] if parts else "", parts[1] if len(parts) > 1 else "", parts[2] if len(parts) > 2 else "", {}) if is_active() else False
                cond_stack.append((cond_ok, cond_ok))
                i += 1
                continue

            if upper == ".IFF":
                if cond_stack:
                    parent_ok = all(a for a, _ in cond_stack[:-1])
                    _, seen = cond_stack[-1]
                    cond_stack[-1] = (parent_ok and not seen, seen)
                else:
                    _add_diag(errors, file, ln, 1, "E", ".IFF вне .IF")
                i += 1
                continue
            if upper == ".IFT":
                if cond_stack:
                    parent_ok = all(a for a, _ in cond_stack[:-1])
                    _, seen = cond_stack[-1]
                    cond_stack[-1] = (parent_ok and seen, seen)
                else:
                    _add_diag(errors, file, ln, 1, "E", ".IFT вне .IF")
                i += 1
                continue
            if upper == ".IFTF":
                if cond_stack:
                    parent_ok = all(a for a, _ in cond_stack[:-1])
                    _, seen = cond_stack[-1]
                    cond_stack[-1] = (parent_ok, seen)
                else:
                    _add_diag(errors, file, ln, 1, "E", ".IFTF вне .IF")
                i += 1
                continue
            if upper == ".ENDC":
                if cond_stack:
                    cond_stack.pop()
                else:
                    _add_diag(errors, file, ln, 1, "E", ".ENDC без .IF")
                i += 1
                continue

            if not is_active():
                i += 1
                continue

            if macro_args:
                line = _substitute_macro_line(line, macro_args)
                stripped = line.strip()
                upper = stripped.upper()

            if upper == ".MEXIT":
                if mexit_flag is not None:
                    mexit_flag[0] = True
                return

            if upper.startswith(".MACRO "):
                header = stripped[6:].strip()
                h_parts = header.split(None, 1)
                m_name = h_parts[0].upper()
                params: list[tuple[str, str | None]] = []
                if len(h_parts) > 1:
                    for p in split_operands(h_parts[1]):
                        if "=" in p:
                            k, v = p.split("=", 1)
                            params.append((k.strip().upper(), v.strip()))
                        else:
                            params.append((p.strip().upper(), None))
                body: list[tuple[str, int]] = []
                depth = 1
                i += 1
                while i < n and depth > 0:
                    _, bln, braw = stream[i]
                    bclean = strip_comment(braw).strip().upper()
                    if bclean.startswith(".MACRO "):
                        depth += 1
                    elif bclean.startswith(".ENDM"):
                        depth -= 1
                        if depth == 0:
                            break
                    body.append((braw, bln))
                    i += 1
                if depth != 0:
                    _add_diag(errors, file, ln, 1, "E", f"незакрытый .MACRO {m_name}")
                macros[m_name] = MacroDef(m_name, params, body)
                i += 1
                continue

            if upper.startswith(".NARG"):
                arg_part = stripped[5:].strip()
                sym = arg_part.split(",")[0].strip() if arg_part else ""
                if not sym:
                    _add_diag(errors, file, ln, 1, "E", "синтаксис .NARG: .NARG sym")
                    i += 1
                    continue
                narg_val = 0
                if macro_args:
                    raw_cnt = macro_args.get("__NARG__", "")
                    if raw_cnt.isdigit():
                        narg_val = int(raw_cnt)
                    else:
                        narg_val = sum(1 for k, v in macro_args.items() if not k.startswith("__") and v != "")
                out.append((file, ln, f"{sym} = {narg_val}"))
                i += 1
                continue

            if upper.startswith(".NCHR"):
                rest = stripped[5:].strip()
                parts = split_operands(rest) if rest else []
                sym = parts[0].strip() if len(parts) >= 1 else ""
                raw_str = rest.split(",", 1)[1].strip() if (len(parts) >= 2 and "," in rest) else ""
                if not sym or not raw_str:
                    _add_diag(errors, file, ln, 1, "E", "синтаксис .NCHR: .NCHR sym, <str>")
                    i += 1
                    continue
                if raw_str.startswith("<") and raw_str.endswith(">") and len(raw_str) >= 2:
                    val_str = raw_str[1:-1]
                elif len(raw_str) >= 2 and raw_str[0] == raw_str[-1] and raw_str[0] in ('"', "'"):
                    val_str = raw_str[1:-1]
                else:
                    val_str = raw_str
                out.append((file, ln, f"{sym} = {len(val_str)}"))
                i += 1
                continue

            if upper.startswith(".MDELETE "):
                for name in split_operands(stripped[8:]):
                    macros.pop(name.upper(), None)
                i += 1
                continue

            if upper.startswith(".REPT "):
                cnt_expr = stripped[5:].strip()
                try:
                    count, _ = eval_expr(cnt_expr, {}, 8, 0, allow_undef=False)
                except ExprError as ex:
                    _add_diag(errors, file, ln, 1, ex.flag, ex.message)
                    count = 0
                if count > max_rept_iters:
                    _add_diag(errors, file, ln, 1, "Q", f"превышен лимит .REPT ({count} > {max_rept_iters})")
                    count = max_rept_iters
                body, next_i = _collect_repeat_body(stream, i + 1, ".ENDR", errors, file, ln)
                for _ in range(max(0, count)):
                    expand_stream(body, inc_stack, inc_depth, macro_depth + 1, macro_args, mexit_flag)
                    if mexit_flag and mexit_flag[0]:
                        break
                i = next_i
                continue

            if re.match(r"^\.IRP(?:C)?(?:\s|$)", upper):
                is_char = bool(re.match(r"^\.IRPC(?:\s|$)", upper))
                rest = re.sub(r"^\.IRP(?:C)?\s*", "", stripped, count=1, flags=re.IGNORECASE).strip()
                parts = split_operands(rest)
                sym = parts[0].upper() if parts else ""
                items_raw = parts[1] if len(parts) > 1 else ""
                if items_raw.startswith("<") and items_raw.endswith(">"):
                    items_raw = items_raw[1:-1]
                items = list(items_raw) if is_char else [x.strip() for x in split_operands(items_raw)]
                body, next_i = _collect_repeat_body(stream, i + 1, ".ENDR", errors, file, ln)
                if len(items) > max_rept_iters:
                    _add_diag(errors, file, ln, 1, "Q", f"превышен лимит итераций ({len(items)} > {max_rept_iters})")
                    items = items[:max_rept_iters]
                for item in items:
                    env = dict(macro_args or {})
                    env[sym] = item
                    expand_stream(body, inc_stack, inc_depth, macro_depth + 1, env, mexit_flag)
                    if mexit_flag and mexit_flag[0]:
                        break
                i = next_i
                continue

            if upper.startswith(".INCLUDE "):
                if inc_depth >= max_include_depth:
                    _add_diag(errors, file, ln, 1, "Q", f"превышена глубина .INCLUDE ({max_include_depth})")
                    i += 1
                    continue
                target = stripped[8:].strip().strip('"').strip("<>")
                inc_path = _resolve_include(target, Path(file).parent if file != "<memory>" else base_dir, search_paths)
                if inc_path is None:
                    _add_diag(errors, file, ln, 1, "E", f"файл .INCLUDE не найден: {target}")
                    i += 1
                    continue
                resolved = inc_path.resolve()
                if resolved in inc_stack:
                    _add_diag(errors, file, ln, 1, "E", f"циклический .INCLUDE: {resolved}")
                    i += 1
                    continue
                inc_lines = [(str(resolved), idx + 1, l) for idx, l in enumerate(resolved.read_text(encoding="utf-8", errors="replace").splitlines())]
                inc_stack.add(resolved)
                expand_stream(inc_lines, inc_stack, inc_depth + 1, macro_depth, None, None)
                inc_stack.remove(resolved)
                i += 1
                continue

            work = stripped
            labels: list[str] = []
            while ":" in work:
                lbl_part, rest = work.split(":", 1)
                lbl_tok = lbl_part.strip()
                if lbl_tok and not any(ch.isspace() for ch in lbl_tok):
                    suffix = "::" if rest.startswith(":") else ":"
                    labels.append(f"{lbl_tok}{suffix}")
                    work = rest[1:].strip() if suffix == "::" else rest.strip()
                else:
                    break
            if work:
                parts = work.split(None, 1)
                mnem = parts[0].upper()
                if mnem in macros:
                    for lbl in labels:
                        out.append((file, ln, lbl))
                    if macro_depth >= max_macro_depth:
                        _add_diag(errors, file, ln, 1, "Q", f"превышена глубина раскрытия макросов ({max_macro_depth})")
                        i += 1
                        continue
                    mdef = macros[mnem]
                    call_ops = split_operands(parts[1]) if len(parts) > 1 else []
                    env: dict[str, str] = {}
                    for idx, (pname, default_val) in enumerate(mdef.params):
                        val = call_ops[idx] if idx < len(call_ops) and call_ops[idx] != "" else (default_val or "")
                        if val.startswith("<") and val.endswith(">"):
                            val = val[1:-1]
                        env[pname] = val
                    env["__NARG__"] = str(len(call_ops))
                    macro_gen_counter += 1
                    env[".MC_GEN"] = f"{macro_gen_counter}$"
                    body_stream = [(file, bln, btext) for btext, bln in mdef.body]
                    call_mexit = [False]
                    expand_stream(body_stream, inc_stack, inc_depth, macro_depth + 1, env, call_mexit)
                    i += 1
                    continue

            out.append((file, ln, line))
            i += 1

        if cond_stack:
            _add_diag(errors, stream[-1][0] if stream else "<memory>", stream[-1][1] if stream else 1, 1, "E", "незакрытый блок .IF/.ENDC")

    expand_stream(raw_lines, set(), 0, 0, None)
    return out


def _collect_repeat_body(
    stream: list[tuple[str, int, str]],
    start: int,
    end_tag: str,
    errors: list[DiagError],
    file: str,
    ln: int,
) -> tuple[list[tuple[str, int, str]], int]:
    body: list[tuple[str, int, str]] = []
    depth = 1
    i = start
    while i < len(stream) and depth > 0:
        f, l, raw = stream[i]
        up = strip_comment(raw).strip().upper()
        if re.match(r"^\.(?:REPT|IRP|IRPC)(?:\s|$)", up):
            depth += 1
        elif up.startswith(end_tag):
            depth -= 1
            if depth == 0:
                return body, i + 1
        body.append((f, l, raw))
        i += 1
    _add_diag(errors, file, ln, 1, "E", f"незакрытый блок {end_tag}")
    return body, i


_LOCAL_LBL_RE = re.compile(r"\b([0-9]+\$)")

def _scope_macro_locals(line: str, mc_gen: str) -> str:
    suffix = re.sub(r"[^A-Za-z0-9]", "", mc_gen)
    if not suffix:
        return line
    return _LOCAL_LBL_RE.sub(rf"__L_\1_{suffix}", line)

def _substitute_macro_line(line: str, env: dict[str, str]) -> str:
    params = {k.upper(): v for k, v in env.items() if (not k.startswith(".") or k.upper() == ".MC_GEN")}
    if not params:
        return line

    token_re = re.compile(r"\^.|'|[A-Za-z.$_][A-Za-z0-9.$_]*|.")
    tokens = token_re.findall(line)
    out: list[str] = []
    i = 0
    n = len(tokens)
    while i < n:
        tok = tokens[i]
        if tok.startswith("^"):
            out.append(tok)
            i += 1
            continue
        if tok == "'":
            i += 1
            continue
        up = tok.upper()
        if up in params:
            out.append(params[up])
            # Пропускаем хвостовой разделитель конкатенации '
            if i + 1 < n and tokens[i + 1] == "'":
                i += 2
                continue
        else:
            out.append(tok)
        i += 1
    rendered = "".join(out)
    mc_gen = params.get(".MC_GEN", "")
    if mc_gen:
        rendered = _scope_macro_locals(rendered, mc_gen)
    return rendered


def _eval_cond(cond: str, a1: str, a2: str, syms: dict[str, int]) -> bool:
    c = cond.strip().upper()
    if c == "B":
        return a1.strip() == ""
    if c == "NB":
        return a1.strip() != ""
    if c == "IDN":
        return a1.strip().upper() == a2.strip().upper()
    if c == "DIF":
        return a1.strip().upper() != a2.strip().upper()
    if c == "DF":
        return a1.strip().upper() in syms
    if c == "NDF":
        return a1.strip().upper() not in syms
    try:
        v, _ = eval_expr(a1, syms, 8, 0, allow_undef=False)
        sv = v - 0x10000 if (v & 0x8000) else v
    except ExprError:
        return False
    return {
        "EQ": sv == 0, "Z": sv == 0,
        "NE": sv != 0, "NZ": sv != 0,
        "GT": sv > 0, "G": sv > 0,
        "GE": sv >= 0, "GTE": sv >= 0,
        "LT": sv < 0, "L": sv < 0,
        "LE": sv <= 0, "LTE": sv <= 0,
    }.get(c, False)


def _resolve_include(target: str, cur_dir: Path, search_paths: list[Path]) -> Path | None:
    candidates = [cur_dir / target, *[(p / target) for p in search_paths]]
    for c in candidates:
        if c.is_file():
            return c
    return None


def encode_operand(
    op: str,
    syms: dict[str, int],
    radix: int,
    pc_after_word: int,
    is_byte: bool,
    allow_undef: bool,
    errors: list[DiagError],
    file: str,
    ln: int,
) -> tuple[int, list[int]]:
    s = op.strip()
    up = s.upper()

    if up in REGS:
        return REGS[up], []
    if up.startswith("@") and up[1:] in REGS:
        return 0o10 | REGS[up[1:]], []

    def _enc_reg(tok: str):
        u = tok.upper()
        if u in REGS:
            return REGS[u]
        v = syms.get(u)
        if isinstance(v, int) and 0 <= v <= 7:
            return v
        return None

    m = re.fullmatch(r"\(([A-Za-z.$_][A-Za-z0-9.$_]*)\)", s)
    if m:
        reg = _enc_reg(m.group(1))
        if reg is not None:
            return 0o10 | reg, []
    m = re.fullmatch(r"\(([A-Za-z.$_][A-Za-z0-9.$_]*)\)\+", s)
    if m:
        reg = _enc_reg(m.group(1))
        if reg is not None:
            if is_byte and reg == 6:
                _add_diag(errors, file, ln, 1, "W", "odd stack adjustment on SP (R6)")
            return 0o20 | reg, []
    m = re.fullmatch(r"@\(([A-Za-z.$_][A-Za-z0-9.$_]*)\)\+", s)
    if m:
        reg = _enc_reg(m.group(1))
        if reg is not None:
            return 0o30 | reg, []
    m = re.fullmatch(r"-\(([A-Za-z.$_][A-Za-z0-9.$_]*)\)", s)
    if m:
        reg = _enc_reg(m.group(1))
        if reg is not None:
            if is_byte and reg == 6:
                _add_diag(errors, file, ln, 1, "W", "odd stack adjustment on SP (R6)")
            return 0o40 | reg, []
    m = re.fullmatch(r"@-\(([A-Za-z.$_][A-Za-z0-9.$_]*)\)", s)
    if m:
        reg = _enc_reg(m.group(1))
        if reg is not None:
            return 0o50 | reg, []

    if s.startswith("@@"):
        _add_diag(errors, file, ln, 1, "E", f"недопустимая двойная косвенная адресация '{s}'")
        return 0o77, [0]

    if s.startswith("@") and not s.startswith("@#") and "(" not in s and up[1:] not in REGS:
        try:
            target, undef = eval_expr(s[1:], syms, radix, pc_after_word, allow_undef=allow_undef)
            if undef and allow_undef:
                return 0o77, [0]
            delta = (target - (pc_after_word + 2)) & 0xFFFF
            return 0o77, [delta]
        except ExprError as ex:
            _add_diag(errors, file, ln, 1, ex.flag, ex.message)
            return 0o77, [0]

    if s.startswith("@#"):
        try:
            val, _ = eval_expr(s[2:], syms, radix, pc_after_word, allow_undef=allow_undef)
            return 0o37, [val & 0xFFFF]
        except ExprError as ex:
            _add_diag(errors, file, ln, 1, ex.flag, ex.message)
            return 0o37, [0]

    if s.startswith("#"):
        try:
            val, undef = eval_expr(s[1:], syms, radix, pc_after_word, allow_undef=allow_undef)
            if is_byte and not undef and (val < -0x80 or val > 0xFF):
                _add_diag(errors, file, ln, 1, "W", f"константа #{s[1:]} выходит за пределы байта")
            return 0o27, [val & 0xFFFF]
        except ExprError as ex:
            _add_diag(errors, file, ln, 1, ex.flag, ex.message)
            return 0o27, [0]

    m_idx = re.fullmatch(r"(@?)([^(]+)\(([A-Za-z0-9]+)\)", s)
    if m_idx and m_idx.group(3).upper() in REGS:
        indirect = bool(m_idx.group(1))
        disp_expr = m_idx.group(2).strip()
        reg = REGS[m_idx.group(3).upper()]
        try:
            val, _ = eval_expr(disp_expr, syms, radix, pc_after_word, allow_undef=allow_undef)
            return (0o70 if indirect else 0o60) | reg, [val & 0xFFFF]
        except ExprError as ex:
            _add_diag(errors, file, ln, 1, ex.flag, ex.message)
            return (0o70 if indirect else 0o60) | reg, [0]

    try:
        target, undef = eval_expr(s, syms, radix, pc_after_word, allow_undef=allow_undef)
        if undef and allow_undef:
            return 0o67, [0]
        delta = (target - (pc_after_word + 2)) & 0xFFFF
        return 0o67, [delta]
    except ExprError as ex:
        _add_diag(errors, file, ln, 1, ex.flag, ex.message)
        return 0o67, [0]



def _resolve_reg_alias(name: str, syms: dict, radix: int, pc: int, allow_undef: bool):
    key = name.strip().upper().lstrip("%")
    if key in REGS:
        return REGS[key]
    sym = syms.get(key)
    if isinstance(sym, int) and 0 <= sym <= 7:
        return sym
    try:
        val, undef = eval_expr(name, syms, radix, pc, allow_undef=allow_undef)
        if isinstance(val, int) and 0 <= val <= 7:
            return val
        if undef and allow_undef:
            return 0
    except Exception:
        if allow_undef:
            return 0
    return None


def _merge_core_spans(spans: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    if not spans:
        return []
    prio = {"CODE": 1, "DATA": 2, "BSS": 3}
    # ????????? ????????? ????????? ?????? ? ?????????? ???????? ?? ?????, ???? ???? ????? loc
    norm: list[tuple[int, int, str]] = []
    cursor = 0
    for s, e, k in spans:
        s_i, e_i = int(s), int(e)
        kind = str(k).upper()
        if kind == "RAD50":
            kind = "DATA"
        if e_i <= s_i:
            continue
        length = e_i - s_i
        if norm and s_i < norm[-1][0]:
            start = cursor
        else:
            start = max(s_i, cursor if kind == "BSS" and norm and norm[-1][2] != "BSS" else s_i)
        end = start + length
        norm.append((start, end, kind))
        cursor = max(cursor, end)

    # ????????? ?????????? ?? ??????: ??????? ????????? ?????????
    byte_kinds: dict[int, str] = {}
    byte_prio: dict[int, int] = {}
    max_off = 0
    for s, e, kind in norm:
        p_val = prio.get(kind, 1)
        for off in range(s, e):
            if p_val >= byte_prio.get(off, 0):
                byte_prio[off] = p_val
                byte_kinds[off] = kind
            if off + 1 > max_off:
                max_off = off + 1

    merged: list[tuple[int, int, str]] = []
    cur_kind: str | None = None
    cur_start = 0
    for off in range(max_off):
        k = byte_kinds.get(off)
        if k != cur_kind:
            if cur_kind is not None:
                merged.append((cur_start, off, cur_kind))
            cur_kind = k
            cur_start = off
    if cur_kind is not None:
        merged.append((cur_start, max_off, cur_kind))
    return merged

def assemble_program(
    source: str,
    *,
    filename: str = "<memory>",
    base_dir: Path | None = None,
    search_paths: list[Path] | None = None,
    radix_default: int = 8,
    max_include_depth: int = 16,
    max_macro_depth: int = 32,
    max_rept_iters: int = 4096,
) -> AssembleResult:
    base = base_dir or Path.cwd()
    inc_paths = search_paths or []
    errors: list[DiagError] = []
    raw_lines = [(filename, i + 1, line) for i, line in enumerate(source.replace("\r\n", "\n").replace("\r", "\n").split("\n"))]
    expanded = _expand_lines(raw_lines, base, inc_paths, max_include_depth, max_macro_depth, max_rept_iters, errors)

    syms: dict[str, int] = {}
    globals_set: set[str] = set()
    weaks_set: set[str] = set()
    entry = 0
    final_words: list[tuple[int, int]] = []
    final_bytes: dict[int, int] = {}
    listing: list[str] = []
    section_spans: list[tuple[int, int, str]] = []

    def run_pass(emit: bool) -> None:
        nonlocal entry
        radix = radix_default
        sections: dict[str, SectionState] = {".TEXT": SectionState()}
        cur = sections[".TEXT"]
        save_stack: list[SectionState] = []
        if emit:
            final_words.clear()
            final_bytes.clear()
            listing.clear()
            section_spans.clear()

        def emit_byte(addr: int, val: int) -> None:
            if emit:
                final_bytes[addr & 0xFFFF] = val & 0xFF
                cur.bytes_map[addr & 0xFFFF] = val & 0xFF

        def emit_word(addr: int, val: int) -> None:
            emit_byte(addr, val & 0xFF)
            emit_byte((addr + 1) & 0xFFFF, (val >> 8) & 0xFF)
            if emit:
                final_words.append((addr & 0xFFFF, val & 0xFFFF))

        for file, ln, line in expanded:
            work = line.strip()
            if not work:
                continue

            m_assign = re.match(r"^([A-Za-z.$_][A-Za-z0-9.$_]*)\s*(==|=)\s*(.*)$", work)
            if m_assign and m_assign.group(1).strip() != ".":
                name = m_assign.group(1).upper()
                rhs = (m_assign.group(3) or "").strip()
                if not rhs:
                    syms[name] = 0
                    continue
                try:
                    val, _ = eval_expr(rhs, syms, radix, cur.pc, allow_undef=not emit)
                except ExprError as ex:
                    if emit:
                        _add_diag(errors, file, ln, 1, ex.flag, ex.message)
                    val = 0
                syms[name] = val & 0xFFFF
                continue
            while True:
                m_lbl = re.match(r"^([A-Za-z0-9.$_]+)(::|:)(?:\s*(.*))?$", work)
                if not m_lbl:
                    break
                lbl = m_lbl.group(1).upper()
                is_global = m_lbl.group(2) == "::"
                syms[lbl] = cur.pc & 0xFFFF
                if is_global:
                    globals_set.add(lbl)
                work = (m_lbl.group(3) or "").strip()
            if not work:
                continue

            if work.startswith(".") and re.match(r"^\.\s*=", work):
                expr_part = work.split("=", 1)[1].strip()
                try:
                    val, _ = eval_expr(expr_part, syms, radix, cur.pc, allow_undef=not emit)
                    cur.pc = val & 0xFFFF
                    syms["."] = cur.pc
                except ExprError as ex:
                    if emit:
                        _add_diag(errors, file, ln, 1, ex.flag, ex.message)
                continue

            parts = work.split(None, 1)
            mnem = parts[0].upper()
            ops = split_operands(parts[1]) if len(parts) > 1 and parts[1].strip() else []
            loc = cur.pc

            if mnem == ".RADIX" and ops:
                try:
                    radix = int(ops[0], 10)
                    if radix not in (2, 8, 10, 16):
                        raise ValueError("radix")
                except ValueError:
                    if emit:
                        _add_diag(errors, file, ln, 1, "E", f"неверный .RADIX '{ops[0]}'")
            elif mnem == ".ORG" and ops:
                try:
                    val, _ = eval_expr(ops[0], syms, radix, cur.pc, allow_undef=not emit)
                    cur.pc = val & 0xFFFF
                except ExprError as ex:
                    if emit:
                        _add_diag(errors, file, ln, 1, ex.flag, ex.message)
            elif mnem == ".END":
                if ops:
                    try:
                        val, undef = eval_expr(ops[0], syms, radix, cur.pc, allow_undef=not emit)
                        if not (undef and not emit):
                            entry = val
                    except ExprError as ex:
                        if emit:
                            _add_diag(errors, file, ln, 1, ex.flag, ex.message)
                        entry = 0
                break
            elif mnem == ".CSECT":
                sname = ops[0].upper() if ops else ".TEXT"
                cur = sections.setdefault(sname, SectionState(name=sname, kind="CSECT"))
            elif mnem == ".ASECT":
                cur = sections.setdefault(".ABS.", SectionState(name=".ABS.", kind="ASECT", attrs={"ABS", "RW"}))
            elif mnem == ".PSECT":
                sname = ops[0].upper() if ops else ".UNNAMED"
                attrs = {a.strip().upper() for a in ops[1:] if a.strip()}
                if "RO" in attrs and "RW" in attrs and emit:
                    _add_diag(errors, file, ln, 1, "E", "конфликт атрибутов RO и RW в .PSECT")
                if "REL" in attrs and "ABS" in attrs and emit:
                    _add_diag(errors, file, ln, 1, "E", "конфликт атрибутов REL и ABS в .PSECT")
                if "OVR" in attrs and "CON" in attrs and emit:
                    _add_diag(errors, file, ln, 1, "E", "конфликт атрибутов OVR и CON в .PSECT")
                cur = sections.setdefault(sname, SectionState(name=sname, kind="PSECT", attrs=attrs or {"REL", "RW"}))
            elif mnem == ".SAVE":
                save_stack.append(SectionState(name=cur.name, kind=cur.kind, attrs=set(cur.attrs), pc=cur.pc))
            elif mnem == ".RESTORE":
                if save_stack:
                    prev = save_stack.pop()
                    cur = sections.setdefault(prev.name, prev)
                    cur.pc = prev.pc
                elif emit:
                    _add_diag(errors, file, ln, 1, "E", "пустой стек .RESTORE")
            elif mnem == ".GLOBL":
                for sym in ops:
                    globals_set.add(sym.upper())
            elif mnem == ".WEAK":
                for sym in ops:
                    weaks_set.add(sym.upper())
            elif mnem == ".SET" and len(ops) == 2:
                try:
                    val, _ = eval_expr(ops[1], syms, radix, cur.pc, allow_undef=not emit)
                    syms[ops[0].upper()] = val & 0xFFFF
                except ExprError as ex:
                    if emit:
                        _add_diag(errors, file, ln, 1, ex.flag, ex.message)
            elif mnem == ".EVEN":
                if cur.pc & 1:
                    cur.pc = (cur.pc + 1) & 0xFFFF
            elif mnem == ".ODD":
                if not (cur.pc & 1):
                    cur.pc = (cur.pc + 1) & 0xFFFF
            elif mnem == ".BLKB":
                cnt = 0
                if ops:
                    try:
                        cnt, _ = eval_expr(ops[0], syms, radix, cur.pc, allow_undef=not emit)
                    except ExprError as ex:
                        if emit:
                            _add_diag(errors, file, ln, 1, ex.flag, ex.message)
                for k in range(cnt):
                    emit_byte((cur.pc + k) & 0xFFFF, 0)
                cur.pc = (cur.pc + cnt) & 0xFFFF
            elif mnem == ".BLKW":
                cnt = 0
                if ops:
                    try:
                        cnt, _ = eval_expr(ops[0], syms, radix, cur.pc, allow_undef=not emit)
                    except ExprError as ex:
                        if emit:
                            _add_diag(errors, file, ln, 1, ex.flag, ex.message)
                for k in range(cnt):
                    emit_word((cur.pc + 2 * k) & 0xFFFF, 0)
                cur.pc = (cur.pc + 2 * cnt) & 0xFFFF
            elif mnem == ".WORD":
                for op in ops:
                    try:
                        val, _ = eval_expr(op, syms, radix, cur.pc, allow_undef=not emit)
                    except ExprError as ex:
                        if emit:
                            _add_diag(errors, file, ln, 1, ex.flag, ex.message)
                        val = 0
                    emit_word(cur.pc, val)
                    cur.pc = (cur.pc + 2) & 0xFFFF
            elif mnem == ".BYTE":
                for op in ops:
                    try:
                        val, _ = eval_expr(op, syms, radix, cur.pc, allow_undef=not emit)
                    except ExprError as ex:
                        if emit:
                            _add_diag(errors, file, ln, 1, ex.flag, ex.message)
                        val = 0
                    emit_byte(cur.pc, val & 0xFF)
                    cur.pc = (cur.pc + 1) & 0xFFFF
            elif mnem in (".ASCII", ".ASCIZ", ".RAD50") and ops:
                raw_arg = ops[0]
                delim = raw_arg[0]
                text = raw_arg[1:-1] if len(raw_arg) >= 2 and raw_arg[-1] == delim else raw_arg[1:]
                if mnem == ".RAD50":
                    for w in rad50_encode(text):
                        emit_word(cur.pc, w)
                        cur.pc = (cur.pc + 2) & 0xFFFF
                else:
                    for ch in text.encode("latin-1", errors="replace"):
                        emit_byte(cur.pc, ch)
                        cur.pc = (cur.pc + 1) & 0xFFFF
                    if mnem == ".ASCIZ":
                        emit_byte(cur.pc, 0)
                        cur.pc = (cur.pc + 1) & 0xFFFF
            elif mnem in (".TITLE", ".SBTTL", ".PAGE", ".ERROR", ".PRINT", ".ENABL", ".DSABL"):
                if mnem == ".ERROR" and emit:
                    _add_diag(errors, file, ln, 1, "E", parts[1] if len(parts) > 1 else ".ERROR")
                elif mnem == ".PRINT" and emit:
                    _add_diag(errors, file, ln, 1, "I", parts[1] if len(parts) > 1 else ".PRINT", severity="info")
            elif mnem == "SOB" and len(ops) == 2:
                reg = _resolve_reg_alias(ops[0], syms, radix, cur.pc, not emit)
                if reg is None:
                    if emit:
                        _add_diag(errors, file, ln, 1, "E", f"неверный регистр SOB '{ops[0]}'")
                    reg = 0
                try:
                    target, undef = eval_expr(ops[1], syms, radix, cur.pc, allow_undef=not emit)
                    if undef and not emit:
                        disp = 0
                    else:
                        if target & 1 and emit:
                            _add_diag(errors, file, ln, 1, "E", f"нечётный адрес SOB '{ops[1]}'")
                        disp = (cur.pc + 2 - target) // 2
                        if not (0 <= disp <= 63) and emit:
                            _add_diag(errors, file, ln, 1, "E", f"выход за пределы SOB '{ops[1]}'")
                    emit_word(cur.pc, 0o077000 | (reg << 6) | (disp & 0o77))
                except ExprError as ex:
                    if emit:
                        _add_diag(errors, file, ln, 1, ex.flag, ex.message)
                    emit_word(cur.pc, 0o077000 | (reg << 6))
                cur.pc = (cur.pc + 2) & 0xFFFF
            elif mnem == "MARK" and len(ops) == 1:
                try:
                    nn, _ = eval_expr(ops[0], syms, radix, cur.pc, allow_undef=not emit)
                    if not (0 <= nn <= 0o77) and emit:
                        _add_diag(errors, file, ln, 1, "E", f"параметр MARK вне 0..77o: {ops[0]}")
                    emit_word(cur.pc, 0o006400 | (nn & 0o77))
                except ExprError as ex:
                    if emit:
                        _add_diag(errors, file, ln, 1, ex.flag, ex.message)
                    emit_word(cur.pc, 0o006400)
                cur.pc = (cur.pc + 2) & 0xFFFF
            elif mnem == ".NTYPE":
                if len(ops) != 2 or not ops[0] or not ops[1]:
                    if emit:
                        _add_diag(errors, file, ln, 1, "E", "синтаксис .NTYPE: .NTYPE sym, aexp")
                else:
                    _nt_errs: list[DiagError] = []
                    _nt_mode, _ = encode_operand(ops[1], syms, radix, cur.pc + 2, False, True, _nt_errs, file, ln)
                    syms[ops[0].strip()] = _nt_mode & 0o77
                continue
            elif mnem in ("EMT", "TRAP") and len(ops) == 1:
                base = 0o104000 if mnem == "EMT" else 0o104400
                try:
                    vec, _ = eval_expr(ops[0], syms, radix, cur.pc, allow_undef=not emit)
                    if not (0 <= vec <= 0xFF) and emit:
                        _add_diag(errors, file, ln, 1, "E", f"вектор {mnem} вне 0..377o: {ops[0]}")
                    emit_word(cur.pc, base | (vec & 0xFF))
                except ExprError as ex:
                    if emit:
                        _add_diag(errors, file, ln, 1, ex.flag, ex.message)
                    emit_word(cur.pc, base)
                cur.pc = (cur.pc + 2) & 0xFFFF
            elif mnem in EIS_OPS and len(ops) == 2:
                reg = REGS.get(ops[1].upper())
                if reg is None:
                    if emit:
                        _add_diag(errors, file, ln, 1, "E", f"неверный регистр {mnem} '{ops[1]}'")
                    reg = 0
                elif mnem == "ASHC" and (reg & 1) and emit:
                    _add_diag(errors, file, ln, 1, "W", f"нечётный регистр пары {mnem} '{ops[1]}'")
                mode, ext = encode_operand(ops[0], syms, radix, cur.pc + 2, False, not emit, errors, file, ln)
                emit_word(cur.pc, EIS_OPS[mnem] | (reg << 6) | mode)
                cur.pc = (cur.pc + 2) & 0xFFFF
                for w in ext:
                    emit_word(cur.pc, w)
                    cur.pc = (cur.pc + 2) & 0xFFFF
            elif mnem in BRANCH_OPS and len(ops) == 1:
                try:
                    target, undef = eval_expr(ops[0], syms, radix, cur.pc, allow_undef=not emit)
                    if undef and not emit:
                        delta = 0
                    else:
                        if target & 1 and emit:
                            _add_diag(errors, file, ln, 1, "E", f"нечётный адрес ветвления '{ops[0]}'")
                        delta = (target - (cur.pc + 2)) // 2
                        if not (-128 <= delta <= 127) and emit:
                            _add_diag(errors, file, ln, 1, "E", f"выход за пределы перехода '{ops[0]}'")
                    emit_word(cur.pc, BRANCH_OPS[mnem] | (delta & 0xFF))
                except ExprError as ex:
                    if emit:
                        _add_diag(errors, file, ln, 1, ex.flag, ex.message)
                    emit_word(cur.pc, BRANCH_OPS[mnem])
                cur.pc = (cur.pc + 2) & 0xFFFF
            elif mnem == "JSR" and len(ops) == 2:
                reg = REGS.get(ops[0].upper(), 7)
                mode, ext = encode_operand(ops[1], syms, radix, cur.pc + 2, False, not emit, errors, file, ln)
                emit_word(cur.pc, 0o004000 | (reg << 6) | mode)
                cur.pc = (cur.pc + 2) & 0xFFFF
                for w in ext:
                    emit_word(cur.pc, w)
                    cur.pc = (cur.pc + 2) & 0xFFFF
            elif mnem in OPS_0:
                base = OPS_0[mnem]
                if mnem == "RTS" and ops:
                    base |= REGS.get(ops[0].upper(), 0)
                emit_word(cur.pc, base)
                cur.pc = (cur.pc + 2) & 0xFFFF
            elif mnem in OPS_1 and len(ops) == 1:
                is_byte = mnem in BYTE_OPS
                mode, ext = encode_operand(ops[0], syms, radix, cur.pc + 2, is_byte, not emit, errors, file, ln)
                emit_word(cur.pc, OPS_1[mnem] | mode)
                cur.pc = (cur.pc + 2) & 0xFFFF
                for w in ext:
                    emit_word(cur.pc, w)
                    cur.pc = (cur.pc + 2) & 0xFFFF
            elif mnem in OPS_2 and len(ops) == 2:
                is_byte = mnem in BYTE_OPS
                src_m, src_ext = encode_operand(ops[0], syms, radix, cur.pc + 2, is_byte, not emit, errors, file, ln)
                dst_m, dst_ext = encode_operand(ops[1], syms, radix, cur.pc + 2 + 2 * len(src_ext), is_byte, not emit, errors, file, ln)
                emit_word(cur.pc, OPS_2[mnem] | (src_m << 6) | dst_m)
                cur.pc = (cur.pc + 2) & 0xFFFF
                for w in (*src_ext, *dst_ext):
                    emit_word(cur.pc, w)
                    cur.pc = (cur.pc + 2) & 0xFFFF
            elif mnem == "XOR" and len(ops) == 2:
                before_errs = len(errors)
                reg = _resolve_reg_alias(ops[0], syms, radix, cur.pc, not emit)
                if reg is None:
                    if emit and len(errors) == before_errs:
                        _add_diag(
                            errors,
                            file,
                            ln,
                            1,
                            "E",
                            f"XOR requires register source (R0..R7), got '{ops[0]}'",
                        )
                    emit_word(cur.pc, 0)
                    cur.pc = (cur.pc + 2) & 0xFFFF
                elif ops[1].strip().startswith("#"):
                    if emit:
                        _add_diag(
                            errors,
                            file,
                            ln,
                            1,
                            "E",
                            f"immediate destination operand is not allowed for XOR: '{ops[1]}'",
                        )
                    emit_word(cur.pc, 0o074000 | (reg << 6))
                    cur.pc = (cur.pc + 2) & 0xFFFF
                else:
                    dst_m, dst_ext = encode_operand(
                        ops[1], syms, radix, cur.pc + 2, False, not emit, errors, file, ln
                    )
                    if dst_m is None:
                        if emit and len(errors) == before_errs:
                            _add_diag(
                                errors,
                                file,
                                ln,
                                1,
                                "E",
                                f"invalid destination operand for XOR: '{ops[1]}'",
                            )
                        emit_word(cur.pc, 0)
                        cur.pc = (cur.pc + 2) & 0xFFFF
                    else:
                        emit_word(cur.pc, 0o074000 | (reg << 6) | dst_m)
                        cur.pc = (cur.pc + 2) & 0xFFFF
                        for w in dst_ext:
                            emit_word(cur.pc, w)
                            cur.pc = (cur.pc + 2) & 0xFFFF
            else:
                if emit:
                    if work.upper().startswith('.IDENT'):
                        _add_diag(errors, file, ln, 1, "O", "Directive .IDENT is excluded by 1806VM2 profile")
                        continue
                    _add_diag(errors, file, ln, 1, "E", f"неизвестная команда или операнды: '{work}'")
                emit_word(cur.pc, 0)
                cur.pc = (cur.pc + 2) & 0xFFFF

            if emit:
                if emit and cur.pc > loc:
                    _up = work.upper()
                    if _up.startswith((".BYTE", ".WORD", ".ASCII", ".ASCIZ", ".RAD50")):
                        section_spans.append((loc, cur.pc, "DATA"))
                    elif _up.startswith((".BLKB", ".BLKW", ".DS")):
                        section_spans.append((loc, cur.pc, "BSS"))
                    else:
                        section_spans.append((loc, cur.pc, "CODE"))
                listing.append(f"{loc:06o}: {work}")

    run_pass(emit=False)
    errors.clear()
    run_pass(emit=True)
    clean_errors = _suppress_cascades(errors)
    return AssembleResult(
        words=final_words,
        bytes_map=final_bytes,
        symbols=syms,
        globals=globals_set,
        weaks=weaks_set,
        entry=entry,
        errors=clean_errors,
        listing=listing,
        section_spans=_merge_core_spans(section_spans),
    )


def to_bin(res: AssembleResult) -> bytes:
    if not res.bytes_map:
        return b""
    start = min(res.bytes_map)
    end = max(res.bytes_map)
    return bytes(res.bytes_map.get(addr, 0) for addr in range(start, end + 1))


def to_hex(res: AssembleResult) -> str:
    lines: list[str] = []
    addrs = sorted(res.bytes_map)
    i = 0
    while i < len(addrs):
        addr = addrs[i]
        chunk: list[int] = []
        while i < len(addrs) and len(chunk) < 16 and addrs[i] == addr + len(chunk):
            chunk.append(res.bytes_map[addrs[i]])
            i += 1
        rec = [len(chunk), (addr >> 8) & 0xFF, addr & 0xFF, 0x00, *chunk]
        csum = (-sum(rec)) & 0xFF
        lines.append(":" + "".join(f"{b:02X}" for b in rec) + f"{csum:02X}")
    lines.append(":00000001FF")
    return "\n".join(lines) + "\n"


def to_lda(res: AssembleResult) -> bytes:
    out = bytearray()
    addrs = sorted(res.bytes_map)
    i = 0
    while i < len(addrs):
        addr = addrs[i]
        chunk: list[int] = []
        while i < len(addrs) and len(chunk) < 240 and addrs[i] == addr + len(chunk):
            chunk.append(res.bytes_map[addrs[i]])
            i += 1
        count = len(chunk) + 6
        rec = [1, 0, count & 0xFF, (count >> 8) & 0xFF, addr & 0xFF, (addr >> 8) & 0xFF, *chunk]
        csum = (-sum(rec)) & 0xFF
        out.extend(rec)
        out.append(csum)
    start_rec = [1, 0, 6, 0, res.entry & 0xFF, (res.entry >> 8) & 0xFF]
    out.extend(start_rec)
    out.append((-sum(start_rec)) & 0xFF)
    return bytes(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Macro-assembler for 1806VM2")
    parser.add_argument("input", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--format", choices=("bin", "hex", "lda"), default="bin")
    parser.add_argument("--base-dir", type=Path)
    parser.add_argument("--radix", type=int, choices=(2, 8, 10, 16), default=8)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    try:
        src = args.input.read_text(encoding="utf-8-sig")
    except OSError as ex:
        print(f"IO error: {ex}", file=sys.stderr)
        return 2

    res = assemble_program(
        src,
        filename=str(args.input),
        base_dir=args.base_dir or args.input.parent,
        radix_default=args.radix,
    )
    for err in res.errors:
        print(f"{err.file}:{err.line}:{err.col}: {err.flag}: {err.message}", file=sys.stderr)

    if res.errors:
        return 1

    if args.output and not args.check:
        if args.format == "bin":
            args.output.write_bytes(to_bin(res))
        elif args.format == "hex":
            args.output.write_text(to_hex(res), encoding="ascii")
        elif args.format == "lda":
            args.output.write_bytes(to_lda(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
