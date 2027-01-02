from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from pathlib import Path
from typing import Callable

RAD50_ALPHABET = " ABCDEFGHIJKLMNOPQRSTUVWXYZ$.0123456789"

ENABL_DEFAULTS: dict[str, bool] = {
    "ABS": False,
    "AMA": False,
    "CDR": False,
    "CRF": True,
    "FPT": False,
    "GBL": True,
    "LC": True,
    "LCM": False,
    "LSB": False,
    "MCL": False,
    "PNC": True,
    "REG": True,
}

LIST_FIELDS: set[str] = {
    "SEQ", "LOC", "BIN", "BEX", "SRC", "COM",
    "MD", "MC", "ME", "MEB", "CND", "LD", "TTM", "SYM",
}

REGISTERS: dict[str, int] = {
    "R0": 0, "R1": 1, "R2": 2, "R3": 3,
    "R4": 4, "R5": 5, "SP": 6, "R6": 6,
    "PC": 7, "R7": 7,
}

SINGLE_OP: dict[str, int] = {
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
    "SWAB": 0o000300,
    "SXT": 0o006700,
    "JMP": 0o000100,
    "MTPS": 0o106400, "MFPS": 0o106700,
}

DOUBLE_OP: dict[str, int] = {
    "MOV": 0o010000, "MOVB": 0o110000,
    "CMP": 0o020000, "CMPB": 0o120000,
    "BIT": 0o030000, "BITB": 0o130000,
    "BIC": 0o040000, "BICB": 0o140000,
    "BIS": 0o050000, "BISB": 0o150000,
    "ADD": 0o060000,
    "SUB": 0o160000,
}

BRANCH_OP: dict[str, int] = {
    "BR": 0o000400, "BNE": 0o001000, "BEQ": 0o001400,
    "BGE": 0o002000, "BLT": 0o002400, "BGT": 0o003000, "BLE": 0o003400,
    "BPL": 0o100000, "BMI": 0o100400, "BHI": 0o101000, "BLOS": 0o101400,
    "BVC": 0o102000, "BVS": 0o102400, "BCC": 0o103000, "BHIS": 0o103000,
    "BCS": 0o103400, "BLO": 0o103400,
}

FIXED_OP: dict[str, int] = {
    "HALT": 0o000000, "WAIT": 0o000001, "RTI": 0o000002,
    "BPT": 0o000003, "IOT": 0o000004, "RESET": 0o000005, "RTT": 0o000006,
    "NOP": 0o000240,
    "CLC": 0o000241, "CLV": 0o000242, "CLZ": 0o000244, "CLN": 0o000250, "CCC": 0o000257,
    "SEC": 0o000261, "SEV": 0o000262, "SEZ": 0o000264, "SEN": 0o000270, "SCC": 0o000277,
}


@dataclass
class Diagnostic:
    line: int
    code: str
    message: str


@dataclass
class MacroDef:
    name: str
    params: list[tuple[str, str]]
    body: list[str]


@dataclass
class SectionState:
    name: str
    kind: str
    loc: int
    bytes_out: dict[int, int]


@dataclass
class CondFrame:
    active: bool
    parent_active: bool
    seen_false: bool = False


@dataclass
class AssemblerContext:
    radix: int = 8
    pass_num: int = 1
    current_section: str = ".MAIN."
    sections: dict[str, SectionState] = field(default_factory=dict)
    section_stack: list[str] = field(default_factory=list)
    symbols: dict[str, int] = field(default_factory=dict)
    local_labels: dict[tuple[int, int], int] = field(default_factory=dict)
    local_block_id: int = 0
    weak_symbols: set[str] = field(default_factory=set)
    globl_symbols: set[str] = field(default_factory=set)
    macros: dict[str, MacroDef] = field(default_factory=dict)
    cond_stack: list[CondFrame] = field(default_factory=list)
    enabl: dict[str, bool] = field(default_factory=lambda: dict(ENABL_DEFAULTS))
    list_flags: dict[str, bool] = field(
        default_factory=lambda: {k: (k not in {"ME", "MEB", "LD"}) for k in LIST_FIELDS}
    )
    list_level: int = 0
    cross_enabled: bool = True
    cross_refs: dict[str, list[int]] = field(default_factory=dict)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    listing: list[str] = field(default_factory=list)
    entry_symbol: str | None = None
    macro_counter: int = 0

    def ensure_section(self, name: str, kind: str = "REL", default_loc: int = 0o1000) -> SectionState:
        key = name.upper()
        if key not in self.sections:
            self.sections[key] = SectionState(name=key, kind=kind, loc=default_loc, bytes_out={})
        return self.sections[key]

    @property
    def sec(self) -> SectionState:
        return self.ensure_section(self.current_section)

    @property
    def loc(self) -> int:
        return self.sec.loc

    @loc.setter
    def loc(self, value: int) -> None:
        self.sec.loc = value & 0xFFFF

    @property
    def cond_active(self) -> bool:
        return all(f.active for f in self.cond_stack)

    def diag(self, line_no: int, code: str, message: str) -> None:
        self.diagnostics.append(Diagnostic(line=line_no, code=code, message=message))

    def emit_byte(self, line_no: int, value: int) -> None:
        if self.pass_num == 2 and self.enabl.get("PNC", True):
            self.sec.bytes_out[self.loc] = value & 0xFF
        self.loc = (self.loc + 1) & 0xFFFF

    def emit_word(self, line_no: int, value: int) -> None:
        w = value & 0xFFFF
        self.emit_byte(line_no, w & 0xFF)
        self.emit_byte(line_no, (w >> 8) & 0xFF)


DirectiveHandler = Callable[[AssemblerContext, int, str], None]


class DirectiveRegistry:
    def __init__(self) -> None:
        self._handlers: dict[str, tuple[bool, DirectiveHandler]] = {}

    def register(self, name: str, handler: DirectiveHandler, *, allow_in_inactive_cond: bool = False) -> None:
        self._handlers[name.upper()] = (allow_in_inactive_cond, handler)

    def get(self, name: str) -> tuple[bool, DirectiveHandler] | None:
        return self._handlers.get(name.upper())


def split_top_level(text: str, sep: str = ",") -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth_angle = 0
    depth_paren = 0
    in_quotes = False
    for ch in text:
        if in_quotes:
            buf.append(ch)
            if ch == '"':
                in_quotes = False
            continue
        if ch == '"' and depth_angle == 0 and depth_paren == 0:
            in_quotes = True
            buf.append(ch)
            continue
        if ch == "<":
            depth_angle += 1
        elif ch == ">":
            depth_angle = max(0, depth_angle - 1)
        elif ch == "(":
            depth_paren += 1
        elif ch == ")":
            depth_paren = max(0, depth_paren - 1)
        if ch == sep and depth_angle == 0 and depth_paren == 0:
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail or parts:
        parts.append(tail)
    return [p for p in parts if p != ""]


def strip_comment(line: str, ctx: AssemblerContext) -> str:
    if ctx.enabl.get("CDR", False) and len(line) >= 72:
        line = line[:72]
    in_quote = False
    for i, ch in enumerate(line):
        if ch == '"':
            in_quote = not in_quote
        elif ch == ";" and not in_quote:
            return line[:i]
    return line


def parse_number(token: str, default_radix: int = 8) -> int:
    s = token.strip()
    if not s:
        raise ValueError("Empty number")
    sign = -1 if s.startswith("-") else 1
    if s[0] in "+-":
        s = s[1:].strip()
    if s.startswith(("0x", "0X")):
        return sign * int(s[2:], 16)
    if s.startswith(("0b", "0B")):
        return sign * int(s[2:], 2)
    if s.endswith((".", "D", "d")):
        return sign * int(s[:-1], 10)
    if s.startswith(("^X", "^x")):
        return sign * int(s[2:], 16)
    if s.startswith(("^D", "^d")):
        return sign * int(s[2:], 10)
    if s.startswith(("^O", "^o")):
        return sign * int(s[2:], 8)
    if s.startswith(("^B", "^b")):
        return sign * int(s[2:], 2)
    return sign * int(s, default_radix)


def resolve_local_label(tok: str, ctx: AssemblerContext, line_no: int) -> int | None:
    m = re.fullmatch(r"([1-9][0-9]*)(\$)", tok.strip())
    if not m:
        return None
    num = int(m.group(1))
    key = (ctx.local_block_id, num)
    if key in ctx.local_labels:
        return ctx.local_labels[key]
    if ctx.pass_num == 2:
        ctx.diag(line_no, "U", f"Undefined local label: {tok}")
    return 0


def eval_expr(expr: str, ctx: AssemblerContext, line_no: int) -> int:
    s = expr.strip()
    if not s:
        ctx.diag(line_no, "E", "Empty expression")
        return 0
    if len(s) >= 2 and s[0] == "'" and s[1] != "'":
        return ord(s[1]) & 0xFF
    if s == ".":
        return ctx.loc

    token_re = re.compile(r"(?<![A-Za-z0-9_.$])(?:0[xXoObB][0-9A-Fa-f]+|\^?[xXdDoObB][0-9A-Fa-f]+|[1-9][0-9]*\$|\d+\.?)(?![A-Za-z0-9_.$])|[A-Za-z_.$][A-Za-z0-9_.$]*")

    def _sub_tok(m: re.Match[str]) -> str:
        tok = m.group(0)
        if tok == ".":
            return str(ctx.loc)
        if tok.endswith("$") and tok[:-1].isdigit():
            val = resolve_local_label(tok, ctx, line_no)
            return str(val if val is not None else 0)
        if tok[0].isdigit() or tok.startswith("^"):
            try:
                return str(parse_number(tok, ctx.radix))
            except ValueError:
                return "0"
        key = tok if ctx.enabl.get("LC", True) else tok.upper()
        if key in ctx.symbols:
            return str(ctx.symbols[key])
        if tok.upper() in ctx.symbols:
            return str(ctx.symbols[tok.upper()])
        if key in ctx.weak_symbols or tok.upper() in ctx.weak_symbols:
            return "0"
        if ctx.pass_num == 2:
            ctx.diag(line_no, "U", f"Undefined symbol: {tok}")
        return "0"

    py_expr = token_re.sub(_sub_tok, s)
    py_expr = py_expr.replace("!", " ^ ")
    if not re.fullmatch(r"[0-9+\-*/%&|^~() \t]+", py_expr):
        ctx.diag(line_no, "E", f"Invalid expression: {expr}")
        return 0
    try:
        val = eval(py_expr, {"__builtins__": {}}, {})
        return int(val) & 0xFFFF
    except ZeroDivisionError:
        ctx.diag(line_no, "E", f"Division by zero: {expr}")
        return 0
    except Exception as exc:
        ctx.diag(line_no, "E", f"Expression error ({exc}): {expr}")
        return 0


def parse_reg(tok: str, ctx: AssemblerContext) -> int | None:
    if not ctx.enabl.get("REG", True):
        return None
    u = tok.strip().upper()
    if u.startswith("%") and u[1:] in {"0", "1", "2", "3", "4", "5", "6", "7"}:
        u = "R" + u[1:]
    return REGISTERS.get(u)


def encode_operand(op: str, ctx: AssemblerContext, line_no: int) -> tuple[int, list[int]]:
    s = op.strip()
    if s.startswith("@#"):
        val = eval_expr(s[2:], ctx, line_no)
        return 0o37, [val & 0xFFFF]
    if s.startswith("#"):
        val = eval_expr(s[1:], ctx, line_no)
        return 0o27, [val & 0xFFFF]

    deferred = False
    if s.startswith("@"):
        deferred = True
        s = s[1:].strip()

    m = re.fullmatch(r"-\(\s*([A-Za-z0-9%]+)\s*\)", s)
    if m and (reg := parse_reg(m.group(1), ctx)) is not None:
        return (0o50 | reg) if deferred else (0o40 | reg), []

    m = re.fullmatch(r"\(\s*([A-Za-z0-9%]+)\s*\)\+", s)
    if m and (reg := parse_reg(m.group(1), ctx)) is not None:
        return (0o30 | reg) if deferred else (0o20 | reg), []

    m = re.fullmatch(r"\(\s*([A-Za-z0-9%]+)\s*\)", s)
    if m and (reg := parse_reg(m.group(1), ctx)) is not None:
        return (0o70 | reg) if deferred else (0o10 | reg), []

    m = re.fullmatch(r"(.+?)\(\s*([A-Za-z0-9%]+)\s*\)", s)
    if m and (reg := parse_reg(m.group(2), ctx)) is not None:
        disp = eval_expr(m.group(1), ctx, line_no)
        return (0o70 | reg) if deferred else (0o60 | reg), [disp & 0xFFFF]

    if (reg := parse_reg(s, ctx)) is not None:
        return (0o10 | reg) if deferred else reg, []

    target = eval_expr(s, ctx, line_no)
    if ctx.enabl.get("AMA", False):
        return (0o37 if deferred else 0o67), [target & 0xFFFF]
    delta = (target - ((ctx.loc + 4) & 0xFFFF)) & 0xFFFF
    if delta >= 0x8000:
        delta -= 0x10000
    return (0o77 if deferred else 0o67), [delta & 0xFFFF]


def encode_rad50_words(text: str) -> list[int]:
    cleaned = "".join(ch for ch in text.upper() if ch in RAD50_ALPHABET)
    while len(cleaned) % 3 != 0:
        cleaned += " "
    out: list[int] = []
    for i in range(0, len(cleaned), 3):
        c1 = RAD50_ALPHABET.index(cleaned[i])
        c2 = RAD50_ALPHABET.index(cleaned[i + 1])
        c3 = RAD50_ALPHABET.index(cleaned[i + 2])
        out.append(((c1 * 40 + c2) * 40 + c3) & 0xFFFF)
    return out


def encode_packed_bytes(text: str) -> list[int]:
    raw = text.encode("ascii", errors="replace")
    if len(raw) % 2 == 1:
        raw += b"\x00"
    out: list[int] = []
    for i in range(0, len(raw), 2):
        out.append((((raw[i] >> 4) & 0x0F) << 4) | (raw[i + 1] & 0x0F))
    return out


def parse_string_args(operand: str, ctx: AssemblerContext, line_no: int) -> list[str] | None:
    parts = split_top_level(operand)
    if not parts:
        ctx.diag(line_no, "E", "Missing string argument")
        return None
    strings: list[str] = []
    for p in parts:
        if len(p) < 2 or p[0] != p[-1] or p[0] not in {'"', "/"}:
            ctx.diag(line_no, "E", f"Invalid or unterminated string literal: {p}")
            return None
        strings.append(p[1:-1])
    return strings


def bind_macro_args(params: list[tuple[str, str]], call_args: list[str], ctx: AssemblerContext, line_no: int) -> dict[str, str]:
    bound = {name.upper(): default for name, default in params}
    order = [name.upper() for name, _ in params]
    pos_idx = 0
    for raw in call_args:
        arg = raw.strip()
        if arg.startswith("<") and arg.endswith(">") and len(arg) >= 2:
            arg = arg[1:-1]
        if "=" in arg and not arg.startswith("#"):
            k, v = [x.strip() for x in arg.split("=", 1)]
            ku = k.upper()
            if ku not in bound:
                ctx.diag(line_no, "E", f"Unknown keyword macro argument: {k}")
                continue
            bound[ku] = v
        else:
            if pos_idx < len(order):
                bound[order[pos_idx]] = arg
                pos_idx += 1
    return bound


def expand_macro_body(body: list[str], bindings: dict[str, str], suffix: str) -> list[str]:
    out: list[str] = []
    sorted_keys = sorted(bindings.keys(), key=len, reverse=True)
    for line in body:
        expanded = line
        # 1) ?????????? ??????? ???? 'CH -> 'A (????????? ??????? ??? .BYTE/.WORD)
        for k in sorted_keys:
            v = bindings[k]
            expanded = re.sub(rf"(?<![A-Za-z0-9_.$])'{re.escape(k)}(?=\s|,|;|$|\))", f"'{v}", expanded, flags=re.IGNORECASE)
        # 2) ???????? ???????????? ' (MACRO-11 / 1806): ??????? ' ?????? ??????????? ?????????
        for k in sorted_keys:
            v = bindings[k]
            expanded = re.sub(rf"'{re.escape(k)}'", v, expanded, flags=re.IGNORECASE)
            expanded = re.sub(rf"'{re.escape(k)}(?=[A-Za-z0-9_.$])", v, expanded, flags=re.IGNORECASE)
            expanded = re.sub(rf"(?<=[A-Za-z0-9_.$])'{re.escape(k)}", v, expanded, flags=re.IGNORECASE)
        # 3) ??????? ??????????? ?????????? ?? ???????? ??????
        for k in sorted_keys:
            v = bindings[k]
            expanded = re.sub(rf"(?<![A-Za-z0-9_.$]){re.escape(k)}(?![A-Za-z0-9_.$])", v, expanded, flags=re.IGNORECASE)
        # 4) ????????? ????? ???? LAB? -> LAB_<suffix>
        expanded = re.sub(r"([A-Za-z_.$][A-Za-z0-9_.$]*)\?", rf"\1_{suffix}", expanded)
        out.append(expanded)
    return out


def eval_iif_cond(cond: str, arg: str, ctx: AssemblerContext, line_no: int) -> bool:
    c = cond.strip().upper()
    sym = arg.strip().upper()
    if c == "DF":
        return sym in ctx.symbols
    if c == "NDF":
        return sym not in ctx.symbols
    val = eval_expr(arg, ctx, line_no)
    if val >= 0x8000:
        val -= 0x10000
    table = {
        "EQ": val == 0,
        "NE": val != 0,
        "GT": val > 0,
        "LT": val < 0,
        "GE": val >= 0,
        "LE": val <= 0,
    }
    if c not in table:
        if re.fullmatch(r"[+-]?(?:0[xXoObB])?[0-9A-Fa-f]+", c):
            num_cond = int(c, 0)
            return (num_cond != 0) if (val != 0) else (num_cond == 0)
        ctx.diag(line_no, "E", f"Unsupported .IIF condition: {cond}")
        return False
    return table[c]


def build_registry() -> DirectiveRegistry:
    reg = DirectiveRegistry()

    def h_mdelete(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        names = split_top_level(operand)
        if not names:
            ctx.diag(line_no, "E", ".MDELETE requires macro names")
            return
        deleted = getattr(ctx, "_deleted_macros", None)
        if deleted is None:
            deleted = set()
            setattr(ctx, "_deleted_macros", deleted)
        del_line = getattr(ctx, "_deleted_macro_line", None)
        if del_line is None:
            del_line = {}
            setattr(ctx, "_deleted_macro_line", del_line)
        for n in names:
            key = n.upper()
            deleted.add(key)
            del_line[key] = line_no
            ctx.macros.pop(key, None)

    def h_error(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        ctx.diag(line_no, "E", f".ERROR: {operand.strip()}")

    def h_print(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        op = operand.strip()
        if not op:
            ctx.diag(line_no, "E", ".PRINT requires an operand")
            return
        ctx.diag(line_no, "P", f".PRINT: {op}")

    def h_rad50(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        strings = parse_string_args(operand, ctx, line_no)
        if strings is None:
            return
        for s in strings:
            for w in encode_rad50_words(s):
                ctx.emit_word(line_no, w)

    def h_packed(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        strings = parse_string_args(operand, ctx, line_no)
        if strings is None:
            return
        for s in strings:
            for b in encode_packed_bytes(s):
                ctx.emit_byte(line_no, b)

    def h_odd(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        if operand.strip():
            ctx.diag(line_no, "E", ".ODD takes no operands")
            return
        if (ctx.loc & 1) == 0:
            ctx.emit_byte(line_no, 0)

    def h_even(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        if (ctx.loc & 1) == 1:
            ctx.emit_byte(line_no, 0)

    def h_asect(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        ctx.current_section = ".ABS."
        ctx.ensure_section(".ABS.", kind="ABS", default_loc=0)

    def h_save(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        ctx.section_stack.append(ctx.current_section)

    def h_restore(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        if not ctx.section_stack:
            ctx.diag(line_no, "E", ".RESTORE with empty section stack")
            return
        ctx.current_section = ctx.section_stack.pop()

    def h_weak(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        syms = split_top_level(operand)
        if not syms:
            ctx.diag(line_no, "E", ".WEAK requires symbol names")
            return
        for sym in syms:
            u = sym.upper()
            ctx.weak_symbols.add(u)
            ctx.symbols.setdefault(u, 0)

    def h_globl(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        for sym in split_top_level(operand):
            ctx.globl_symbols.add(sym.upper())

    def h_cross(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        if operand.strip():
            ctx.diag(line_no, "E", ".CROSS takes no operands")
            return
        ctx.cross_enabled = True
        ctx.enabl["CRF"] = True

    def h_nocross(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        if operand.strip():
            ctx.diag(line_no, "E", ".NOCROSS takes no operands")
            return
        ctx.cross_enabled = False
        ctx.enabl["CRF"] = False

    def _apply_enabl(ctx: AssemblerContext, line_no: int, operand: str, enabled: bool) -> None:
        args = split_top_level(operand)
        if not args:
            ctx.diag(line_no, "E", "Missing flag arguments")
            return
        for a in args:
            key = a.upper()
            if key not in ctx.enabl:
                ctx.diag(line_no, "E", f"Unknown flag: {a}")
                continue
            ctx.enabl[key] = enabled
            if key == "CRF":
                ctx.cross_enabled = enabled

    def h_enabl(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        _apply_enabl(ctx, line_no, operand, True)

    def h_dsabl(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        _apply_enabl(ctx, line_no, operand, False)

    def _apply_list(ctx: AssemblerContext, line_no: int, operand: str, is_list: bool) -> None:
        args = split_top_level(operand)
        if not args:
            ctx.list_level += 1 if is_list else -1
            return
        for a in args:
            key = a.upper()
            if key not in LIST_FIELDS:
                ctx.diag(line_no, "E", f"Unknown listing field: {a}")
                continue
            ctx.list_flags[key] = is_list

    def h_list(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        _apply_list(ctx, line_no, operand, True)

    def h_nlist(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        _apply_list(ctx, line_no, operand, False)

    def h_word(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        h_even(ctx, line_no, "")
        for p in split_top_level(operand):
            ctx.emit_word(line_no, eval_expr(p, ctx, line_no))

    def h_byte(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        for p in split_top_level(operand):
            if len(p) >= 2 and p[0] == '"' and p[-1] == '"':
                for ch in p[1:-1].encode("ascii", errors="replace"):
                    ctx.emit_byte(line_no, ch)
            else:
                ctx.emit_byte(line_no, eval_expr(p, ctx, line_no) & 0xFF)

    def h_blkb(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        cnt = eval_expr(operand, ctx, line_no)
        for _ in range(max(0, cnt)):
            ctx.emit_byte(line_no, 0)

    def h_blkw(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        h_even(ctx, line_no, "")
        cnt = eval_expr(operand, ctx, line_no)
        for _ in range(max(0, cnt)):
            ctx.emit_word(line_no, 0)

    def h_radix(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        val = eval_expr(operand, ctx, line_no)
        if val in {2, 8, 10, 16}:
            ctx.radix = val
        else:
            ctx.diag(line_no, "E", f"Unsupported radix: {val}")

    def h_asorg(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        sec = ctx.ensure_section(".ABS.", kind="ABS", default_loc=0)
        ctx.current_section = ".ABS."
        if operand.strip():
            sec.loc = eval_expr(operand.strip(), ctx, line_no) & 0xFFFF

    def h_psect(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        parts = split_top_level(operand)
        name = (parts[0].strip() if parts else ".MAIN.").upper()
        kind = "ABS" if any(p.strip().upper() == "ABS" for p in parts[1:]) else "REL"
        default_loc = 0 if kind == "ABS" else 0o1000
        ctx.ensure_section(name, kind=kind, default_loc=default_loc)
        ctx.current_section = name

    def h_ascii(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        strings = parse_string_args(operand, ctx, line_no)
        if strings is None:
            return
        for s in strings:
            for b in s.encode("ascii", errors="replace"):
                ctx.emit_byte(line_no, b)

    def h_asciz(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        h_ascii(ctx, line_no, operand)
        if not ctx.diagnostics or ctx.diagnostics[-1].line != line_no:
            ctx.emit_byte(line_no, 0)

    def h_meta_noop(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        return

    def h_end(ctx: AssemblerContext, line_no: int, operand: str) -> None:
        if operand.strip():
            ctx.entry_symbol = operand.strip().upper()

    reg.register(".MDELETE", h_mdelete)
    reg.register(".ERROR", h_error)
    reg.register(".PRINT", h_print)
    reg.register(".RAD50", h_rad50)
    reg.register(".PACKED", h_packed)
    reg.register(".ODD", h_odd)
    reg.register(".EVEN", h_even)
    reg.register(".ASECT", h_asect)
    reg.register(".SAVE", h_save)
    reg.register(".RESTORE", h_restore)
    reg.register(".WEAK", h_weak)
    reg.register(".GLOBL", h_globl)
    reg.register(".CROSS", h_cross)
    reg.register(".NOCROSS", h_nocross)
    reg.register(".ENABL", h_enabl)
    reg.register(".DSABL", h_dsabl)
    reg.register(".LIST", h_list)
    reg.register(".NLIST", h_nlist)
    reg.register(".WORD", h_word)
    reg.register(".BYTE", h_byte)
    reg.register(".BLKB", h_blkb)
    reg.register(".BLKW", h_blkw)
    reg.register(".RADIX", h_radix)
    reg.register(".ASORG", h_asorg)
    reg.register(".PSECT", h_psect)
    reg.register(".CSECT", h_psect)
    reg.register(".MCALL", h_meta_noop)
    reg.register(".LIBRARY", h_meta_noop)
    reg.register(".TITLE", h_meta_noop)
    reg.register(".SBTTL", h_meta_noop)
    def h_ident_excluded(ctx, line_no, operand):
        ctx.diag(line_no, "O", "Directive .IDENT is excluded by 1806VM2 profile")
    reg.register(".IDENT", h_ident_excluded)
    reg.register(".ASCII", h_ascii)
    reg.register(".ASCIZ", h_asciz)
    reg.register(".END", h_end)
    return reg


DEFAULT_REGISTRY = build_registry()


def _collect_block(
    lines: list[str],
    start_i: int,
    open_prefixes: tuple[str, ...],
    close_prefix: str,
    *,
    return_closed: bool = False,
) -> tuple[list[str], int] | tuple[list[str], int, bool]:
    body: list[str] = []
    depth = 1
    i = start_i + 1
    n = len(lines)
    closed = False
    while i < n and depth > 0:
        s = lines[i].strip().upper()
        if s.startswith(open_prefixes):
            depth += 1
        elif s.startswith(close_prefix):
            depth -= 1
            if depth == 0:
                closed = True
                break
        body.append(lines[i])
        i += 1
    if return_closed:
        return body, i, closed
    return body, i


def preprocess_macros_and_blocks(lines: list[str], ctx: AssemblerContext) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    i = 0
    n = len(lines)
    while i < n:
        line_no = i + 1
        raw = lines[i]
        stripped = raw.strip()

        m_rem = re.match(r"^\.REM\s+(\S)(.*)$", stripped, flags=re.IGNORECASE)
        if m_rem:
            delim = m_rem.group(1)
            if delim in m_rem.group(2):
                i += 1
                continue
            i += 1
            while i < n and delim not in lines[i]:
                i += 1
            i += 1
            continue

        m_mac = re.match(r"^\.MACRO\s+([A-Za-z_.$][A-Za-z0-9_.$]*)(.*)$", stripped, flags=re.IGNORECASE)
        if m_mac:
            name = m_mac.group(1).upper()
            raw_params = split_top_level(m_mac.group(2))
            params: list[tuple[str, str]] = []
            for p in raw_params:
                if "=" in p:
                    k, v = [x.strip() for x in p.split("=", 1)]
                    params.append((k, v))
                else:
                    params.append((p, ""))
            body, i, closed = _collect_block(lines, i, (".MACRO",), ".ENDM", return_closed=True)
            if not closed:
                ctx.diag(line_no, "E", f"Unclosed .MACRO {name} (missing .ENDM)")
            macro_def = MacroDef(name=name, params=params, body=body)
            ctx.macros[name] = macro_def
            macro_def_line = getattr(ctx, "_macro_def_line", None)
            if macro_def_line is None:
                macro_def_line = {}
                setattr(ctx, "_macro_def_line", macro_def_line)
            macro_def_line[name] = i + 1
            history = getattr(ctx, "_macro_history", None)
            if history is None:
                history = {}
                setattr(ctx, "_macro_history", history)
            history.setdefault(name, []).append(macro_def)
            i += 1
            continue

        m_rept = re.match(r"^\.REPT\s+(.+)$", stripped, flags=re.IGNORECASE)
        if m_rept:
            count = eval_expr(m_rept.group(1), ctx, line_no)
            body, i, closed = _collect_block(lines, i, (".REPT", ".IRP", ".IRPC"), ".ENDR", return_closed=True)
            if not closed:
                ctx.diag(line_no, "E", "Unclosed .REPT (missing .ENDR)")
            for _ in range(max(0, count)):
                ctx.macro_counter += 1
                for b_line in expand_macro_body(body, {}, str(ctx.macro_counter)):
                    out.append((line_no, b_line))
            i += 1
            continue

        m_irp = re.match(r"^\.IRP\s+([A-Za-z_.$][A-Za-z0-9_.$]*)\s*,\s*(.+)$", stripped, flags=re.IGNORECASE)
        if m_irp:
            param = m_irp.group(1).upper()
            arg_list = m_irp.group(2).strip()
            if arg_list.startswith("<") and arg_list.endswith(">") and len(arg_list) >= 2:
                arg_list = arg_list[1:-1]
            items_arg = split_top_level(arg_list)
            body, i, closed = _collect_block(lines, i, (".REPT", ".IRP", ".IRPC"), ".ENDR", return_closed=True)
            if not closed:
                ctx.diag(line_no, "E", "Unclosed .IRP (missing .ENDR)")
            for val in items_arg:
                ctx.macro_counter += 1
                for b_line in expand_macro_body(body, {param: val}, str(ctx.macro_counter)):
                    out.append((line_no, b_line))
            i += 1
            continue

        m_irpc = re.match(r"^\.IRPC\s+([A-Za-z_.$][A-Za-z0-9_.$]*)\s*,\s*(.+)$", stripped, flags=re.IGNORECASE)
        if m_irpc:
            param = m_irpc.group(1).upper()
            chars = m_irpc.group(2).strip()
            if chars.startswith("<") and chars.endswith(">") and len(chars) >= 2:
                chars = chars[1:-1]
            body, i, closed = _collect_block(lines, i, (".REPT", ".IRP", ".IRPC"), ".ENDR", return_closed=True)
            if not closed:
                ctx.diag(line_no, "E", "Unclosed .IRPC (missing .ENDR)")
            for ch in chars:
                ctx.macro_counter += 1
                for b_line in expand_macro_body(body, {param: ch}, str(ctx.macro_counter)):
                    out.append((line_no, b_line))
            i += 1
            continue

        out.append((line_no, raw))
        i += 1
    return out


def _run_pass(lines: list[str], ctx: AssemblerContext, registry: DirectiveRegistry) -> None:
    ctx.sections.clear()
    ctx.section_stack.clear()
    ctx.local_labels.clear()
    ctx.local_block_id = 0
    ctx.current_section = ".MAIN."
    ctx.ensure_section(".MAIN.", kind="REL", default_loc=0o1000)
    ctx.cond_stack.clear()
    ctx.diagnostics.clear()
    ctx.listing.clear()
    ctx.radix = 8

    items = preprocess_macros_and_blocks(lines, ctx)
    idx = 0
    while idx < len(items):
        line_no, raw = items[idx]
        code_part = strip_comment(raw, ctx).strip()
        if not code_part:
            idx += 1
            continue

        while ":" in code_part:
            lbl, rest = code_part.split(":", 1)
            lbl = lbl.strip()
            if lbl:
                m_loc = re.fullmatch(r"([1-9][0-9]*)\$", lbl)
                if m_loc:
                    ctx.local_labels[(ctx.local_block_id, int(m_loc.group(1)))] = ctx.loc
                else:
                    key = lbl.upper()
                    ctx.symbols[key] = ctx.loc
                    if not ctx.enabl.get("LSB", False):
                        ctx.local_block_id += 1
                    if ctx.cross_enabled:
                        ctx.cross_refs.setdefault(key, []).append(line_no)
            code_part = rest.strip()
        if not code_part:
            idx += 1
            continue

        m_assign = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)\s*(==|=)\s*(.+)$", code_part)
        if m_assign:
            lhs = m_assign.group(1).strip()
            rhs = m_assign.group(3).strip()
            if ctx.cond_active:
                val = eval_expr(rhs, ctx, line_no)
                if lhs == ".":
                    ctx.loc = val
                else:
                    ctx.symbols[lhs.upper()] = val
            idx += 1
            continue

        parts = code_part.split(None, 1)
        mnem = parts[0].upper()
        operand = parts[1].strip() if len(parts) > 1 else ""

        if mnem in {".IF", ".IFDF", ".IFNDF", ".IFDEF", ".IFNDEF"}:
            if mnem in {".IFDF", ".IFDEF"}:
                active = operand.upper() in ctx.symbols
            elif mnem in {".IFNDF", ".IFNDEF"}:
                active = operand.upper() not in ctx.symbols
            else:
                c_parts = split_top_level(operand)
                sym_key = c_parts[0].strip().upper()
                if len(c_parts) == 1 and sym_key in ctx.symbols:
                    active = (ctx.symbols[sym_key] != 0)
                elif len(c_parts) == 1 and re.fullmatch(r"[+-]?(?:0[xXoObB])?[0-9]+", c_parts[0]):
                    active = (parse_number(c_parts[0], ctx.radix) != 0)
                else:
                    active = eval_iif_cond(c_parts[0], c_parts[1] if len(c_parts) > 1 else "0", ctx, line_no)
            parent = ctx.cond_active
            ctx.cond_stack.append(CondFrame(active=parent and active, parent_active=parent, seen_false=not active))
            idx += 1
            continue
        if mnem == ".IFF":
            if ctx.cond_stack:
                top = ctx.cond_stack[-1]
                top.active = top.parent_active and (not top.active)
            idx += 1
            continue
        if mnem == ".IFT":
            if ctx.cond_stack:
                top = ctx.cond_stack[-1]
                top.active = top.parent_active and (not top.seen_false)
            idx += 1
            continue
        if mnem == ".IFTF":
            if ctx.cond_stack:
                top = ctx.cond_stack[-1]
                top.active = top.parent_active
            idx += 1
            continue
        if mnem == ".ENDC":
            if ctx.cond_stack:
                ctx.cond_stack.pop()
            else:
                ctx.diag(line_no, "E", ".ENDC without matching .IF")
            idx += 1
            continue

        if mnem == ".IIF":
            if not ctx.cond_active:
                idx += 1
                continue
            c_parts = split_top_level(operand)
            if len(c_parts) < 3:
                ctx.diag(line_no, "E", ".IIF requires cond, arg, statement")
                idx += 1
                continue
            if eval_iif_cond(c_parts[0], c_parts[1], ctx, line_no):
                stmt = ",".join(c_parts[2:]).strip()
                items.insert(idx + 1, (line_no, stmt))
            idx += 1
            continue

        entry = registry.get(mnem)
        if entry is not None:
            allow_inactive, handler = entry
            if ctx.cond_active or allow_inactive:
                handler(ctx, line_no, operand)
            idx += 1
            continue

        if not ctx.cond_active:
            idx += 1
            continue

        deleted = getattr(ctx, "_deleted_macros", set())
        del_line = getattr(ctx, "_deleted_macro_line", {})
        def_line = getattr(ctx, "_macro_def_line", {})
        history = getattr(ctx, "_macro_history", {})
        if mnem in deleted and mnem not in ctx.macros:
            last_del = del_line.get(mnem, -1)
            last_def = def_line.get(mnem, -1)
            if last_def > last_del and history.get(mnem):
                ctx.macros[mnem] = history[mnem][-1]
                deleted.discard(mnem)
            else:
                ctx.diag(line_no, "E", f"Call to deleted macro: {mnem}")
                idx += 1
                continue
        if mnem in ctx.macros:
            macro = ctx.macros[mnem]
            call_args = split_top_level(operand) if operand else []
            bindings = bind_macro_args(macro.params, call_args, ctx, line_no)
            ctx.macro_counter += 1
            expanded = expand_macro_body(macro.body, bindings, str(ctx.macro_counter))
            for offset, exp_line in enumerate(expanded, start=1):
                items.insert(idx + offset, (line_no, exp_line))
            idx += 1
            continue

        if mnem in FIXED_OP:
            ctx.emit_word(line_no, FIXED_OP[mnem])
        elif mnem in SINGLE_OP:
            mode, exts = encode_operand(operand, ctx, line_no)
            ctx.emit_word(line_no, SINGLE_OP[mnem] | mode)
            for w in exts:
                ctx.emit_word(line_no, w)
        elif mnem in DOUBLE_OP:
            ops = split_top_level(operand)
            if len(ops) != 2:
                ctx.diag(line_no, "E", f"{mnem} requires 2 operands")
            else:
                src_mode, src_exts = encode_operand(ops[0], ctx, line_no)
                dst_mode, dst_exts = encode_operand(ops[1], ctx, line_no)
                ctx.emit_word(line_no, DOUBLE_OP[mnem] | (src_mode << 6) | dst_mode)
                for w in src_exts + dst_exts:
                    ctx.emit_word(line_no, w)
        elif mnem in BRANCH_OP:
            target = eval_expr(operand, ctx, line_no)
            delta = (target - (ctx.loc + 2)) // 2
            if not (-128 <= delta <= 127) and ctx.pass_num == 2:
                ctx.diag(line_no, "E", f"Branch out of range: {mnem} {operand}")
            ctx.emit_word(line_no, BRANCH_OP[mnem] | (delta & 0xFF))
        else:
            ctx.diag(line_no, "E", f"Unknown instruction or directive: {mnem}")

        idx += 1

    if ctx.cond_stack and ctx.pass_num == 2:
        ctx.diag(len(lines), "E", "Unclosed .IF/.ENDC block")


def assemble_source(source: str, registry: DirectiveRegistry = DEFAULT_REGISTRY) -> AssemblerContext:
    lines = source.splitlines()
    ctx = AssemblerContext()
    ctx.pass_num = 1
    _run_pass(lines, ctx, registry)
    ctx.pass_num = 2
    _run_pass(lines, ctx, registry)
    return ctx


def audit_manifest(manifest_path: Path, cases_dir: Path) -> dict[str, int]:
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    cases = data.get("cases", [])
    stats = {"total": len(cases), "ok_match": 0, "diag_match": 0, "mismatch": 0, "missing": 0}
    for entry in cases:
        rel = (entry.get("file") or "").strip()
        if not rel:
            stats["missing"] += 1
            continue
        path = cases_dir / Path(rel).name
        if not path.is_file():
            stats["missing"] += 1
            continue
        ctx = assemble_source(path.read_text(encoding="utf-8", errors="replace"))
        has_err = any(d.code in {"E", "U"} for d in ctx.diagnostics)
        expected = (entry.get("expected") or "OK").upper()
        if expected == "DIAG":
            if has_err:
                stats["diag_match"] += 1
            else:
                stats["mismatch"] += 1
        else:
            if not has_err:
                stats["ok_match"] += 1
            else:
                stats["mismatch"] += 1
    return stats