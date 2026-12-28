from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class MacroDef:
    name: str
    params: list[tuple[str, str | None]]
    body: list[str]


@dataclass
class SectionBuffer:
    name: str
    is_abs: bool = False
    base: int = 0
    pc: int = 0
    data: bytearray = field(default_factory=bytearray)
    listing: list[tuple[int, bytes, str]] = field(default_factory=list)


REG_MAP = {
    "R0": 0, "R1": 1, "R2": 2, "R3": 3, "R4": 4, "R5": 5,
    "SP": 6, "R6": 6, "PC": 7, "R7": 7,
}

BRANCH_OPCODES = {
    "BR": 0o000400, "BNE": 0o001000, "BEQ": 0o001400,
    "BGE": 0o002000, "BLT": 0o002400, "BGT": 0o003000, "BLE": 0o003400,
    "BPL": 0o100000, "BMI": 0o100400, "BHI": 0o101000, "BLOS": 0o101400,
    "BVC": 0o102000, "BVS": 0o102400, "BHIS": 0o103000, "BCC": 0o103000,
    "BLO": 0o103400, "BCS": 0o103400,
}

SINGLE_OP = {
    "CLR": 0o005000, "COM": 0o005100, "INC": 0o005200, "DEC": 0o005300,
    "NEG": 0o005400, "ADC": 0o005500, "SBC": 0o005600, "TST": 0o005700,
    "ROR": 0o006000, "ROL": 0o006100, "ASR": 0o006200, "ASL": 0o006300,
    "SXT": 0o006700, "SWAB": 0o000300,
    "CLRB": 0o105000, "COMB": 0o105100, "INCB": 0o105200, "DECB": 0o105300,
    "NEGB": 0o105400, "ADCB": 0o105500, "SBCB": 0o105600, "TSTB": 0o105700,
    "RORB": 0o106000, "ROLB": 0o106100, "ASRB": 0o106200, "ASLB": 0o106300,
    "MTPS": 0o106400, "MFPS": 0o106700,
}

DOUBLE_OP = {
    "MOV": 0o010000, "CMP": 0o020000, "BIT": 0o030000, "BIC": 0o040000, "BIS": 0o050000,
    "ADD": 0o060000, "SUB": 0o160000,
    "MOVB": 0o110000, "CMPB": 0o120000, "BITB": 0o130000, "BICB": 0o140000, "BISB": 0o150000,
}

REG_SRC_OP = {
    "MUL": 0o070000, "DIV": 0o071000, "ASH": 0o072000, "ASHC": 0o073000,
    "XOR": 0o074000,
}

FIXED_OP = {
    "HALT": 0o000000, "WAIT": 0o000001, "RTI": 0o000002, "BPT": 0o000003,
    "IOT": 0o000004, "RESET": 0o000005, "RTT": 0o000006,
    "NOP": 0o000240, "CLC": 0o000241, "CLV": 0o000242, "CLZ": 0o000244, "CLN": 0o000250,
    "CCC": 0o000257, "SEC": 0o000261, "SEV": 0o000262, "SEZ": 0o000264, "SEN": 0o000270,
    "SCC": 0o000277,
}


def strip_comment(line: str) -> str:
    in_str = False
    for i, ch in enumerate(line):
        if ch == '"':
            in_str = not in_str
        elif ch == ";" and not in_str:
            return line[:i]
    return line


def split_operands(text: str) -> list[str]:
    parts, cur, depth, in_str = [], [], 0, False
    for ch in text:
        if ch == '"':
            in_str = not in_str
            cur.append(ch)
        elif not in_str:
            if ch in "(<[":
                depth += 1
            elif ch in ")>]":
                depth -= 1
            if ch == "," and depth == 0:
                parts.append("".join(cur).strip())
                cur = []
                continue
            cur.append(ch)
        else:
            cur.append(ch)
    if "".join(cur).strip():
        parts.append("".join(cur).strip())
    return parts


def unwrap_angle(s: str) -> str:
    t = s.strip()
    if t.startswith("<") and t.endswith(">"):
        return t[1:-1]
    return t


def parse_number(token: str, default_radix: int) -> int:
    t = token.strip()
    sign = -1 if t.startswith("-") else 1
    if t[0:1] in "+-":
        t = t[1:].strip()
    up = t.upper()
    if up.startswith("0X"):
        return sign * int(t[2:], 16)
    if up.startswith("0O"):
        return sign * int(t[2:], 8)
    if up.startswith("^O"):
        return sign * int(t[2:], 8)
    if up.startswith("^D"):
        return sign * int(t[2:], 10)
    if up.startswith("^X"):
        return sign * int(t[2:], 16)
    if up.startswith("^A") and len(t) >= 3:
        ch = t[2]
        return sign * ord(ch)
    if t.endswith(".") and t[:-1].isdigit():
        return sign * int(t[:-1], 10)
    return sign * int(t, default_radix)


def eval_expr(expr: str, symbols: dict[str, int], pc: int, radix: int) -> int:
    expr = expr.strip()
    if expr == ".":
        return pc

    def repl_caret(match: re.Match[str]) -> str:
        prefix = match.group(1).upper()
        val = match.group(2)
        if prefix == "A":
            return str(ord(val[0]))
        if prefix == "O":
            return str(int(val, 8))
        if prefix == "D":
            return str(int(val, 10))
        if prefix == "X":
            return str(int(val, 16))
        return match.group(0)

    expr = re.sub(r"\^A(?=[\x27\x22])", lambda _m: str(ord("A")), expr, flags=re.I)
    expr = re.sub(r"\^([ODX])([0-9A-Fa-f]+)", repl_caret, expr, flags=re.I)
    expr = re.sub(r"\^A(.)", lambda m: str(ord(m.group(1))), expr, flags=re.I)

    def repl_quote(match: re.Match[str]) -> str:
        body = match.group(1)
        if body.startswith("\\"):
            ch = body.encode("utf-8").decode("unicode_escape")[0]
            return str(ord(ch))
        return str(ord(body))

    expr = re.sub(r"'([^'\\]|\\.)'", repl_quote, expr)

    def repl_tok(match: re.Match[str]) -> str:
        tok = match.group(0)
        if tok == ".":
            return str(pc)
        up = tok.upper()
        if up in REG_MAP:
            return str(REG_MAP[up])
        if tok in symbols:
            return str(symbols[tok])
        if up in symbols:
            return str(symbols[up])
        if up == "NARG":
            return str(symbols.get("NARG", 0))
        if re.fullmatch(r"[0-9A-Fa-f]+\.?", tok):
            return str(parse_number(tok, radix))
        raise KeyError(f"Unknown symbol: {tok}")

    py_expr = re.sub(r"\b[A-Za-z_$][A-Za-z0-9_$]*\.?|\.", repl_tok, expr)
    py_expr = py_expr.replace("!", "|").replace("&", "&")
    return int(eval(py_expr, {"__builtins__": {}}, {}))

def parse_macro_params(raw_params: str) -> list[tuple[str, str | None]]:
    result: list[tuple[str, str | None]] = []
    for item in split_operands(raw_params):
        if not item:
            continue
        if "=" in item:
            k, v = item.split("=", 1)
            result.append((k.strip(), unwrap_angle(v)))
        else:
            result.append((item.strip(), None))
    return result


def collect_block(lines: list[str], start: int, open_tags: tuple[str, ...], close_tag: str) -> tuple[list[str], int]:
    depth = 1
    body: list[str] = []
    i = start
    while i < len(lines):
        up = strip_comment(lines[i]).strip().upper()
        head = up.split(None, 1)[0] if up else ""
        if head in open_tags:
            depth += 1
        elif head == close_tag:
            depth -= 1
            if depth == 0:
                return body, i + 1
        body.append(lines[i])
        i += 1
    raise ValueError(f"Unclosed block, expected {close_tag}")


def preprocess(lines: list[str], base_dir: Path | None = None, depth: int = 0) -> list[str]:
    if depth > 32:
        raise RecursionError("Macro/INCLUDE nesting depth exceeded")
    macros: dict[str, MacroDef] = {}
    out: list[str] = []
    seq = 0
    i = 0

    def expand_body(body: list[str], bindings: dict[str, str], local_id: int) -> list[str]:
        expanded: list[str] = []
        for raw in body:
            line = raw
            for k, v in bindings.items():
                line = re.sub(rf"\b{re.escape(k)}\b", v, line)
            line = re.sub(r"\\\$", f"L{local_id}_", line)
            expanded.append(line)
        return preprocess(expanded, base_dir=base_dir, depth=depth + 1)

    while i < len(lines):
        stripped = strip_comment(lines[i]).strip()
        if not stripped:
            i += 1
            continue

        prep_label = ""
        prep_line = stripped
        if ":" in stripped and not stripped.lstrip().startswith("."):
            lbl_p, rest_p = stripped.split(":", 1)
            if lbl_p.strip() and not any(ch.isspace() for ch in lbl_p.strip()):
                prep_label = lbl_p.strip() + ":"
                prep_line = rest_p.strip()
        parts = prep_line.split(None, 1) if prep_line else []
        head = parts[0].upper() if parts else ""
        rest = parts[1].strip() if len(parts) > 1 else ""

        if head == ".INCLUDE":
            inc_name = unwrap_angle(rest.strip('"'))
            inc_path = (base_dir / inc_name) if base_dir else Path(inc_name)
            inc_lines = inc_path.read_text(encoding="utf-8").splitlines()
            out.extend(preprocess(inc_lines, base_dir=inc_path.parent, depth=depth + 1))
            i += 1
            continue

        if head == ".MACRO":
            m_parts = rest.split(None, 1)
            m_name = m_parts[0].upper()
            m_params = parse_macro_params(m_parts[1]) if len(m_parts) > 1 else []
            body, i = collect_block(lines, i + 1, (".MACRO",), ".ENDM")
            macros[m_name] = MacroDef(name=m_name, params=m_params, body=body)
            continue

        if head == ".REPT":
            count = int(rest, 0) if rest.startswith(("0x", "0o")) else int(rest, 8)
            body, i = collect_block(lines, i + 1, (".REPT", ".IRP", ".IRPC"), ".ENDR")
            if prep_label:
                out.append(prep_label)
            for _ in range(max(0, count)):
                seq += 1
                out.extend(expand_body(body, {}, seq))
            continue

        if head == ".IRP":
            args = split_operands(rest)
            sym = args[0].strip()
            items = [unwrap_angle(x) for x in args[1:]]
            body, i = collect_block(lines, i + 1, (".REPT", ".IRP", ".IRPC"), ".ENDR")
            if prep_label:
                out.append(prep_label)
            for item in items:
                seq += 1
                out.extend(expand_body(body, {sym: item}, seq))
            continue

        if head == ".IRPC":
            args = split_operands(rest)
            sym = args[0].strip()
            chars = unwrap_angle(args[1])
            body, i = collect_block(lines, i + 1, (".REPT", ".IRP", ".IRPC"), ".ENDR")
            if prep_label:
                out.append(prep_label)
            for ch in chars:
                seq += 1
                out.extend(expand_body(body, {sym: ch}, seq))
            continue

        # ????? ??????? (? ???????????? ?????? ????? ???)
        label_prefix = ""
        call_line = stripped
        if ":" in stripped and not stripped.startswith("."):
            lbl, after = stripped.split(":", 1)
            label_prefix = lbl.strip() + ":"
            call_line = after.strip()
        if call_line:
            c_parts = call_line.split(None, 1)
            m_name = c_parts[0].upper()
            if m_name in macros:
                macro = macros[m_name]
                c_args = [unwrap_angle(a) for a in split_operands(c_parts[1])] if len(c_parts) > 1 else []
                bindings: dict[str, str] = {"NARG": str(len(c_args))}
                for idx, (p_name, p_def) in enumerate(macro.params):
                    if idx < len(c_args) and c_args[idx] != "":
                        bindings[p_name] = c_args[idx]
                    elif p_def is not None:
                        bindings[p_name] = p_def
                    else:
                        bindings[p_name] = ""
                seq += 1
                if label_prefix:
                    out.append(label_prefix)
                out.extend(expand_body(macro.body, bindings, seq))
                i += 1
                continue

        out.append(lines[i])
        i += 1

    # ????????? ?????? ??? ????????? ??????? ???????? (?? 8 ???????)
    if macros and out:
        expanded = out
        for _ in range(8):
            changed = False
            nxt: list[str] = []
            for ln in expanded:
                s = ln.strip()
                if not s or s.startswith((".", ";")):
                    nxt.append(ln)
                    continue
                body = s
                prefix = ""
                if ":" in body and not body.startswith("."):
                    lbl, rest = body.split(":", 1)
                    if lbl.strip() and not any(ch.isspace() for ch in lbl.strip()):
                        prefix = lbl.strip() + ": "
                        body = rest.strip()
                parts = body.split(None, 1) if body else []
                mname = parts[0].upper() if parts else ""
                if mname in macros:
                    args = split_operands(parts[1]) if len(parts) > 1 else []
                    m_def = macros[mname]
                    m_params = getattr(m_def, "params", getattr(m_def, "args", []))
                    m_body = getattr(m_def, "body", getattr(m_def, "lines", []))
                    repl_lines = list(m_body)
                    param_map: dict[str, str] = {}
                    for idx_p, raw_p in enumerate(m_params):
                        p_str = str(raw_p)
                        if "=" in p_str:
                            p_name, p_default = p_str.split("=", 1)
                            p_name = p_name.strip()
                            p_val = args[idx_p].strip() if idx_p < len(args) and args[idx_p].strip() else p_default.strip()
                        else:
                            p_name = p_str.strip()
                            p_val = args[idx_p].strip() if idx_p < len(args) else ""
                        if p_name:
                            param_map[p_name] = p_val
                    narg_val = str(sum(1 for a in args if a.strip()))
                    repl_lines = _expand_macro_def_v3(m_def, args, macros)
                    if prefix:
                        nxt.append(prefix.rstrip())
                    nxt.extend(repl_lines)
                    changed = True
                else:
                    nxt.append(ln)
            expanded = nxt
            if not changed:
                break
        return expanded
    return out


def encode_operand(
    op: str,
    symbols: dict[str, int],
    pc: int,
    radix: int,
    pass_num: int,
) -> tuple[int, list[int]]:
    s = op.strip()
    up = s.upper()
    if up in REG_MAP:
        return REG_MAP[up], []
    if s.startswith("@#"):
        val = eval_expr(s[2:], symbols, pc + 2, radix) if pass_num == 2 else 0
        return 0o37, [val & 0xFFFF]
    if s.startswith("#"):
        val = eval_expr(s[1:], symbols, pc + 2, radix) if pass_num == 2 else 0
        return 0o27, [val & 0xFFFF]
    if s.startswith("@(") and s.endswith(")+"):
        return 0o30 | REG_MAP[s[2:-2].strip().upper()], []
    if s.endswith(")+") and "(" in s:
        inner = s[s.index("(") + 1 : -2].strip().upper()
        return 0o20 | REG_MAP[inner], []
    if s.startswith("@-(") and s.endswith(")"):
        return 0o50 | REG_MAP[s[3:-1].strip().upper()], []
    if s.startswith("-(") and s.endswith(")"):
        return 0o40 | REG_MAP[s[2:-1].strip().upper()], []
    if s.startswith("@") and "(" in s and s.endswith(")"):
        idx = s.index("(")
        disp = eval_expr(s[1:idx], symbols, pc + 2, radix) if pass_num == 2 else 0
        return 0o70 | REG_MAP[s[idx + 1 : -1].strip().upper()], [disp & 0xFFFF]
    if "(" in s and s.endswith(")"):
        idx = s.index("(")
        disp = eval_expr(s[:idx], symbols, pc + 2, radix) if pass_num == 2 else 0
        return 0o60 | REG_MAP[s[idx + 1 : -1].strip().upper()], [disp & 0xFFFF]
    if s.startswith("@"):
        target = eval_expr(s[1:], symbols, pc + 2, radix) if pass_num == 2 else 0
        return 0o67, [(target - (pc + 4)) & 0xFFFF]
    target = eval_expr(s, symbols, pc + 2, radix) if pass_num == 2 else 0
    return 0o67, [(target - (pc + 4)) & 0xFFFF]



def _expand_macro_def_v3(macro_def, args: list[str], macros: dict, depth: int = 0) -> list[str]:
    # nested_macro_fix_v3
    if depth > 8:
        return list(getattr(macro_def, "body", getattr(macro_def, "lines", [])))
    params = list(getattr(macro_def, "params", getattr(macro_def, "args", [])))
    body = list(getattr(macro_def, "body", getattr(macro_def, "lines", [])))
    mapping: dict[str, str] = {}
    for i, raw_p in enumerate(params):
        ps = str(raw_p).strip()
        if "=" in ps:
            name, default = ps.split("=", 1)
            name = name.strip()
            val = args[i].strip() if i < len(args) and args[i].strip() else default.strip()
        else:
            name = ps
            val = args[i].strip() if i < len(args) else ""
        if name:
            mapping[name] = val
    narg = str(sum(1 for a in args if a.strip()))
    out: list[str] = []
    for line in body:
        cur = line
        for name, val in mapping.items():
            cur = re.sub(rf"\b{re.escape(name)}\b", val, cur)
        cur = re.sub(r"\bNARG\b", narg, cur, flags=re.I)
        stripped = cur.strip()
        head = stripped.split(None, 1)[0].upper() if stripped else ""
        if head in macros and not stripped.startswith("."):
            sub_args = split_operands(stripped.split(None, 1)[1]) if len(stripped.split(None, 1)) > 1 else []
            out.extend(_expand_macro_def_v3(macros[head], sub_args, macros, depth + 1))
        else:
            out.append(cur)
    return out


def assemble_program(source: str, base_dir: Path | None = None) -> dict:
    lines = preprocess(source.splitlines(), base_dir=base_dir)
    symbols: dict[str, int] = {}
    start_addr: int | None = None
    sections: dict[str, SectionBuffer] = {}
    order: list[str] = []

    def run_pass(pass_num: int) -> None:
        nonlocal start_addr
        sections.clear()
        order.clear()
        cur_name = ".MAIN"
        sections[cur_name] = SectionBuffer(name=cur_name, is_abs=False, base=0, pc=0)
        order.append(cur_name)
        radix = 8
        cond_stack: list[tuple[bool, bool]] = []  # (active, seen_true)

        def is_active() -> bool:
            return all(a for a, _ in cond_stack)

        def cur_sec() -> SectionBuffer:
            return sections[cur_name]

        def emit_word(w: int, src_line: str = "") -> None:
            sec = cur_sec()
            addr = sec.pc & 0xFFFF
            raw = (w & 0xFFFF).to_bytes(2, "little")
            if pass_num == 2 and not sec.is_abs:
                sec.data.extend(raw)
                sec.listing.append((addr, raw, src_line))
            sec.pc = (sec.pc + 2) & 0xFFFF

        def emit_byte(b: int, src_line: str = "") -> None:
            sec = cur_sec()
            addr = sec.pc & 0xFFFF
            raw = bytes([b & 0xFF])
            if pass_num == 2 and not sec.is_abs:
                sec.data.extend(raw)
                sec.listing.append((addr, raw, src_line))
            sec.pc = (sec.pc + 1) & 0xFFFF

        for raw_line in lines:
            clean = strip_comment(raw_line).strip()
            if not clean:
                continue

            cond_scan = clean
            pending_labels: list[str] = []
            while ":" in cond_scan and not cond_scan.lstrip().startswith("."):
                lbl_c, after_c = cond_scan.split(":", 1)
                if lbl_c.strip() and not any(ch.isspace() for ch in lbl_c.strip()):
                    pending_labels.append(lbl_c.strip())
                    cond_scan = after_c.strip()
                else:
                    break
            parts = cond_scan.split(None, 1) if cond_scan else []
            head = parts[0].upper() if parts else ""
            rest = parts[1].strip() if len(parts) > 1 else ""

            # ???????? ???????????
            if head in (".IF", ".IFN", ".IFDEF", ".IFNDEF", ".IFT", ".IFF", ".IFTF", ".ENDC"):
                if head != ".ENDC" and is_active():
                    for lbl_c in pending_labels:
                        symbols[lbl_c] = cur_sec().pc & 0xFFFF
                if head == ".ENDC":
                    cond_stack.pop()
                    continue
                parent_active = is_active()
                if not parent_active:
                    cond_stack.append((False, True))
                    continue
                if head == ".IFT":
                    prev_ok = cond_stack[-1][1] if cond_stack else False
                    cond_stack.append((prev_ok, prev_ok))
                elif head == ".IFF":
                    prev_ok = cond_stack[-1][1] if cond_stack else False
                    cond_stack.append((not prev_ok, prev_ok))
                elif head == ".IFTF":
                    cond_stack.append((True, True))
                elif head == ".IFDEF":
                    ok = rest.strip() in symbols
                    cond_stack.append((ok, ok))
                elif head == ".IFNDEF":
                    ok = rest.strip() not in symbols
                    cond_stack.append((ok, ok))
                else:
                    val = eval_expr(rest, symbols, cur_sec().pc, radix)
                    ok = (val != 0) if head == ".IF" else (val == 0)
                    cond_stack.append((ok, ok))
                continue

            if not is_active():
                continue

            line = clean
            while ":" in line and not line.lstrip().startswith("."):
                lbl, after = line.split(":", 1)
                lbl = lbl.strip()
                if lbl:
                    symbols[lbl] = cur_sec().pc & 0xFFFF
                line = after.strip()
                if not line:
                    break
            if not line:
                continue

            assign = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)\s*={1,2}\s*(.+)$", line)
            if assign:
                name, expr = assign.group(1), assign.group(2)
                if name == ".":
                    cur_sec().pc = eval_expr(expr, symbols, cur_sec().pc, radix) & 0xFFFF
                else:
                    val = eval_expr(expr, symbols, cur_sec().pc, radix) if pass_num == 2 or "." not in expr else cur_sec().pc
                    symbols[name] = val & 0xFFFF
                continue

            parts = line.split(None, 1)
            mnem = parts[0].upper()
            rest = parts[1].strip() if len(parts) > 1 else ""
            ops = split_operands(rest) if rest else []

            if mnem == ".RADIX":
                r_tok = ops[0].strip().rstrip(".")
                radix = int(r_tok, 10)
            elif mnem == ".ASECT":
                cur_name = ".ASECT"
                if cur_name not in sections:
                    sections[cur_name] = SectionBuffer(name=cur_name, is_abs=True, base=0, pc=0)
                    order.append(cur_name)
                sections[cur_name].pc = 0
            elif mnem == ".CSECT":
                sec_name = ops[0].strip() if ops else ".CSECT"
                if sec_name not in sections:
                    sections[sec_name] = SectionBuffer(name=sec_name, is_abs=False, base=sections[cur_name].pc, pc=0)
                    order.append(sec_name)
                cur_name = sec_name
            elif mnem == ".EVEN":
                if cur_sec().pc & 1:
                    emit_byte(0, line)
            elif mnem == ".ODD":
                if not (cur_sec().pc & 1):
                    emit_byte(0, line)
            elif mnem == ".END":
                if ops and pass_num == 2:
                    start_addr = eval_expr(ops[0], symbols, cur_sec().pc, radix) & 0xFFFF
                break
            elif mnem == ".WORD":
                for op in ops:
                    val = eval_expr(op, symbols, cur_sec().pc, radix) if pass_num == 2 else 0
                    emit_word(val, line)
            elif mnem == ".BYTE":
                for op in ops:
                    val = eval_expr(op, symbols, cur_sec().pc, radix) if pass_num == 2 else 0
                    emit_byte(val, line)
            elif mnem in (".ASCII", ".ASCIZ"):
                text = rest.strip().strip('"')
                raw_bytes = text.encode("ascii")
                for idx, b in enumerate(raw_bytes):
                    emit_byte(b, line if idx == 0 else "")
                if mnem == ".ASCIZ":
                    emit_byte(0)
                if cur_sec().pc & 1:
                    emit_byte(0)
            elif mnem == ".BLKW":
                cnt = eval_expr(ops[0], symbols, cur_sec().pc, radix)
                for _ in range(cnt):
                    emit_word(0)
            elif mnem == ".BLKB":
                cnt = eval_expr(ops[0], symbols, cur_sec().pc, radix)
                for _ in range(cnt):
                    emit_byte(0)
            elif mnem in FIXED_OP:
                emit_word(FIXED_OP[mnem], line)
            elif mnem in BRANCH_OPCODES:
                base = BRANCH_OPCODES[mnem]
                pc_now = cur_sec().pc
                if pass_num == 2:
                    target = eval_expr(ops[0], symbols, pc_now, radix)
                    offset = (target - (pc_now + 2)) // 2
                    if not (-128 <= offset <= 127):
                        raise ValueError(f"Branch out of range at {pc_now:o}: {ops[0]}")
                    emit_word(base | (offset & 0xFF), line)
                else:
                    emit_word(base)
            elif mnem in SINGLE_OP:
                pc_now = cur_sec().pc
                dst_m, ext = encode_operand(ops[0], symbols, pc_now, radix, pass_num)
                emit_word(SINGLE_OP[mnem] | dst_m, line)
                for w in ext:
                    emit_word(w)
            elif mnem in DOUBLE_OP:
                pc_now = cur_sec().pc
                src_m, src_ext = encode_operand(ops[0], symbols, pc_now, radix, pass_num)
                dst_m, dst_ext = encode_operand(ops[1], symbols, pc_now + 2 + 2 * len(src_ext), radix, pass_num)
                emit_word(DOUBLE_OP[mnem] | (src_m << 6) | dst_m, line)
                for w in src_ext:
                    emit_word(w)
                for w in dst_ext:
                    emit_word(w)
            elif mnem in REG_SRC_OP:
                pc_now = cur_sec().pc
                src_m, ext = encode_operand(ops[0], symbols, pc_now, radix, pass_num)
                reg = REG_MAP[ops[1].strip().upper()]
                emit_word(REG_SRC_OP[mnem] | (reg << 6) | src_m, line)
                for w in ext:
                    emit_word(w)
            elif mnem == "JSR":
                pc_now = cur_sec().pc
                reg = REG_MAP[ops[0].strip().upper()]
                dst_m, ext = encode_operand(ops[1], symbols, pc_now, radix, pass_num)
                emit_word(0o004000 | (reg << 6) | dst_m, line)
                for w in ext:
                    emit_word(w)
            elif mnem == "RTS":
                emit_word(0o000200 | REG_MAP[ops[0].strip().upper()], line)
            elif mnem == "MARK":
                n = eval_expr(ops[0], symbols, cur_sec().pc, radix) & 0o77
                emit_word(0o006400 | n, line)
            elif mnem == "SOB":
                pc_now = cur_sec().pc
                reg = REG_MAP[ops[0].strip().upper()]
                if pass_num == 2:
                    target = eval_expr(ops[1], symbols, pc_now, radix)
                    disp = ((pc_now + 2) - target) // 2
                    emit_word(0o077000 | (reg << 6) | (disp & 0o77), line)
                else:
                    emit_word(0o077000 | (reg << 6))
            elif mnem in ("EMT", "TRAP"):
                base = 0o104000 if mnem == "EMT" else 0o104400
                code = eval_expr(ops[0], symbols, cur_sec().pc, radix) & 0xFF if ops else 0
                emit_word(base | code, line)
            else:
                raise ValueError(f"Unsupported mnemonic: {mnem}")

    run_pass(1)
    run_pass(2)

    merged = bytearray()
    listing: list[tuple[int, bytes, str]] = []
    for name in order:
        sec = sections[name]
        if not sec.is_abs:
            merged.extend(sec.data)
            listing.extend(sec.listing)

    errors: list[dict] = []
    cond_depth = 0
    for idx, raw_line in enumerate(lines, 1):
        clean = strip_comment(raw_line).strip()
        if not clean:
            continue
        head = clean.split(None, 1)[0].upper()
        if head in (".IF", ".IFN", ".IFDEF", ".IFNDEF", ".IFT", ".IFF", ".IFTF"):
            cond_depth += 1
        elif head == ".ENDC":
            if cond_depth == 0:
                errors.append({"line": idx, "flag": "Z", "message": "Unmatched .ENDC"})
            else:
                cond_depth -= 1
    if cond_depth > 0:
        errors.append({"line": len(lines), "flag": "Z", "message": "Unclosed .IF/.ENDC block"})

    # ????????? ?????? ???????? ????? ?? ?????????????? ???????/????????? ??? ?????? ? ????????
    sym_probe = dict(symbols)
    sym_probe.update(REG_MAP)
    for idx, raw_line in enumerate(lines, 1):
        clean = strip_comment(raw_line).strip()
        if not clean or clean.startswith("."):
            continue
        body = clean
        while ":" in body:
            lbl, rest = body.split(":", 1)
            if lbl.strip() and not any(ch.isspace() for ch in lbl.strip()):
                body = rest.strip()
            else:
                break
        if not body or "=" in body.split(None, 1)[0]:
            continue
        parts = body.split(None, 1)
        mnem = parts[0].upper()
        known = (
            set(FIXED_OP)
            | set(BRANCH_OPCODES)
            | set(SINGLE_OP)
            | set(DOUBLE_OP)
            | set(REG_SRC_OP)
            | {"JSR", "RTS", "MARK", "SOB", "EMT", "TRAP"}
        )
        if mnem.startswith("."):
            continue
        if mnem not in known:
            errors.append({"line": idx, "flag": "E", "message": f"Unsupported mnemonic: {mnem}"})
            continue
        if len(parts) > 1:
            for op in split_operands(parts[1]):
                token = op.lstrip("@#").split("(", 1)[0].strip()
                if not token or token == ".":
                    continue
                if token.startswith("'") or token.startswith("^"):
                    continue
                up = token.upper()
                if up in REG_MAP or token in symbols or up in symbols:
                    continue
                try:
                    parse_number(token, 8)
                except ValueError:
                    errors.append({"line": idx, "flag": "U", "message": f"Unknown symbol: {token}"})

    # unclosed_if_checked
    if "errors" not in locals():
        errors = []
    _if_depth = 0
    _if_open_line = 0
    for _ln, _raw in enumerate(lines, 1):
        _cl = strip_comment(_raw).strip()
        if not _cl:
            continue
        _hd = _cl.split(None, 1)[0].upper()
        if _hd in (".IF", ".IFN", ".IFDEF", ".IFNDEF", ".IFT", ".IFF", ".IFTF"):
            if _if_depth == 0:
                _if_open_line = _ln
            _if_depth += 1
        elif _hd == ".ENDC":
            if _if_depth == 0:
                if not any(e.get("flag") == "Z" for e in errors):
                    errors.append({"line": _ln, "flag": "Z", "message": "Unmatched .ENDC"})
            else:
                _if_depth -= 1
    _src_lines = source.splitlines()
    _src_depth = 0
    _src_open = 0
    for _i, _sraw in enumerate(_src_lines, 1):
        _scl = strip_comment(_sraw).strip()
        if not _scl:
            continue
        _shd = _scl.split(None, 1)[0].upper()
        if _shd in (".IF", ".IFN", ".IFDEF", ".IFNDEF", ".IFT", ".IFF", ".IFTF"):
            if _src_depth == 0:
                _src_open = _i
            _src_depth += 1
        elif _shd == ".ENDC" and _src_depth > 0:
            _src_depth -= 1
    if max(_if_depth, _src_depth) > 0 and not any(e.get("message") == "Unclosed .IF/.ENDC block" for e in errors):
        errors.append({"line": _if_open_line or _src_open or len(_src_lines), "flag": "Z", "message": "Unclosed .IF/.ENDC block"})

    result = {
        "code": bytes(merged),
        "symbols": symbols,
        "entry": start_addr if start_addr is not None else 0,
        "listing": listing,
        "errors": errors,
    }
    result["listing_text"] = format_macro11_listing(result)
    # source_if_guard_v2
    _raw_lines = source.splitlines()
    _depth = 0
    _first_open = 0
    for _i, _line in enumerate(_raw_lines, 1):
        _s = _line.split(";", 1)[0].strip()
        if not _s:
            continue
        _tok = _s.split(None, 1)[0].upper()
        if _tok in (".IF", ".IFN", ".IFDEF", ".IFNDEF", ".IFT", ".IFF", ".IFTF"):
            if _depth == 0:
                _first_open = _i
            _depth += 1
        elif _tok == ".ENDC" and _depth > 0:
            _depth -= 1
    if _depth > 0:
        if "errors" not in locals() or not isinstance(errors, list):
            errors = []
        if not any(e.get("flag") == "Z" and "unclosed" in str(e.get("message", "")).lower() for e in errors):
            errors.append({"line": _first_open or len(_raw_lines), "flag": "Z", "message": "Unclosed .IF/.ENDC block"})
        if isinstance(locals().get("result"), dict):
            result["errors"] = errors
            if "format_macro11_listing" in globals():
                result["listing_text"] = format_macro11_listing(result)
    # source_if_guard_v3
    _raw_lines = source.splitlines()
    _depth = 0
    _first_open = 0
    for _i, _line in enumerate(_raw_lines, 1):
        _s = _line.split(";", 1)[0].strip()
        if not _s:
            continue
        _tok = _s.split(None, 1)[0].upper()
        if _tok in (".IF", ".IFN", ".IFDEF", ".IFNDEF", ".IFT", ".IFF", ".IFTF"):
            if _depth == 0:
                _first_open = _i
            _depth += 1
        elif _tok == ".ENDC" and _depth > 0:
            _depth -= 1
    if _depth > 0:
        if "errors" not in locals() or not isinstance(errors, list):
            errors = []
        if not any(e.get("flag") == "Z" and "unclosed" in str(e.get("message", "")).lower() for e in errors):
            errors.append({"line": _first_open or len(_raw_lines), "flag": "Z", "message": "Unclosed .IF/.ENDC block"})
    if isinstance(locals().get('result'), dict):
        result['errors'] = errors
        if 'format_macro11_listing' in globals():
            result['listing_text'] = format_macro11_listing(result)
    return result



def classify_asm_error(exc: Exception) -> tuple[str, str]:
    msg = str(exc)
    low = msg.lower()
    if isinstance(exc, KeyError) or "unknown symbol" in low:
        return "U", msg
    if isinstance(exc, IndexError):
        if "pop from empty list" in low:
            return "Z", msg
        return "E", msg
    if "branch out of range" in low or "displacement out of range" in low:
        return "A", msg
    if "endc" in low or "unclosed" in low or "cond_stack" in low or "pop from empty list" in low:
        return "Z", msg
    return "E", msg


def format_macro11_listing(res: dict, title: str = "ASM1806") -> str:
    lines: list[str] = [f"{title}  MACRO-11 LISTING", ""]
    err_by_line: dict[int, str] = {}
    for err in res.get("errors", []):
        ln = err.get("line", 0)
        flag = err.get("flag", "E")
        if ln not in err_by_line:
            err_by_line[ln] = flag
        elif flag not in err_by_line[ln]:
            err_by_line[ln] += flag

    for idx, (addr, raw, src_line) in enumerate(res.get("listing", []), 1):
        flag = err_by_line.get(idx, " ")
        words = []
        for i in range(0, len(raw) - (len(raw) % 2), 2):
            w = int.from_bytes(raw[i : i + 2], "little")
            words.append(f"{w:06o}")
        if len(raw) % 2:
            words.append(f"{raw[-1]:03o}B")
        word_col = " ".join(words[:2])
        lines.append(f"{flag:<2} {addr:06o}  {word_col:<13}  {src_line}")

    syms = res.get("symbols", {})
    if syms:
        lines.extend(["", "SYMBOL TABLE", ""])
        for k in sorted(syms):
            lines.append(f"{k:<16} {syms[k]:06o}")

    errs = res.get("errors", [])
    lines.extend(["", f"Errors detected: {len(errs)}"])
    for err in errs:
        lines.append(f"  [{err.get('flag', 'E')}] line {err.get('line', 0)}: {err.get('message', '')}")
    return "\n".join(lines) + "\n"


def to_intel_hex(data: bytes, base_addr: int = 0, width: int = 16) -> str:
    lines: list[str] = []
    for off in range(0, len(data), width):
        chunk = data[off : off + width]
        addr = (base_addr + off) & 0xFFFF
        rec = [len(chunk), (addr >> 8) & 0xFF, addr & 0xFF, 0x00, *chunk]
        chk = (-sum(rec)) & 0xFF
        lines.append(":" + "".join(f"{b:02X}" for b in rec) + f"{chk:02X}")
    lines.append(":00000001FF")
    return "\n".join(lines) + "\n"


def to_lda(data: bytes, load_addr: int = 0, entry_addr: int | None = None) -> bytes:
    out = bytearray()
    off = 0
    while off < len(data):
        chunk = data[off : off + 252]
        addr = (load_addr + off) & 0xFFFF
        blk_len = len(chunk) + 6
        rec = bytearray([1, 0, blk_len & 0xFF, (blk_len >> 8) & 0xFF, addr & 0xFF, (addr >> 8) & 0xFF])
        rec.extend(chunk)
        chk = (-sum(rec)) & 0xFF
        rec.append(chk)
        out.extend(rec)
        off += len(chunk)
    entry = load_addr if entry_addr is None else entry_addr
    trailer = bytearray([1, 0, 6, 0, entry & 0xFF, (entry >> 8) & 0xFF])
    trailer.append((-sum(trailer)) & 0xFF)
    out.extend(trailer)
    return bytes(out)


def main() -> int:
    ap = argparse.ArgumentParser(description="Macro-assembler for KR1806VM2")
    ap.add_argument("source", type=Path)
    ap.add_argument("-o", "--output", type=Path, default=Path("out.bin"))
    ap.add_argument("--hex", type=Path, default=None)
    ap.add_argument("--lda", type=Path, default=None)
    ap.add_argument("--lst", type=Path, default=None)
    ap.add_argument("--sym", type=Path, default=None)
    ap.add_argument("--base", type=lambda s: int(s, 8), default=0o1000)
    args = ap.parse_args()

    res = assemble_program(args.source.read_text(encoding="utf-8"), base_dir=args.source.parent)
    code: bytes = res["code"]
    entry: int = res["entry"]
    symbols: dict[str, int] = res["symbols"]

    args.output.write_bytes(code)
    if args.hex:
        args.hex.write_text(to_intel_hex(code, base_addr=args.base), encoding="utf-8")
    if args.lda:
        args.lda.write_bytes(to_lda(code, load_addr=args.base, entry_addr=entry or args.base))
    if args.lst:
        lst_lines = [f"{addr:06o}  {raw.hex(' ').upper():<12}  {src}" for addr, raw, src in res["listing"]]
        args.lst.write_text("\n".join(lst_lines) + "\n", encoding="utf-8")
    if args.sym:
        args.sym.write_text(json.dumps({k: f"{v:06o}" for k, v in sorted(symbols.items())}, indent=2), encoding="utf-8")

    print(f"Assembled {len(code)} bytes, entry=0o{entry:06o}, symbols={len(symbols)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
