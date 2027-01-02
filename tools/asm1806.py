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
    is_dsect: bool = False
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
    "SXT": 0o006700, "SWAB": 0o000300, "JMP": 0o000100,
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
    if not t:
        raise ValueError("empty number")
    sign = -1 if t.startswith("-") else 1
    if t[0] in "+-":
        t = t[1:]
    up = t.upper()
    if up.startswith("^R") and "#" in up:
        base_str, digits = up[2:].split("#", 1)
        if not base_str.isdigit() or not digits:
            raise ValueError(f"invalid radix literal: {token}")
        base = int(base_str, 10)
        if base not in (2, 8, 10, 16):
            raise ValueError(f"unsupported radix: {base}")
        return sign * int(digits, base)
    if up.startswith("0X"):
        return sign * int(t[2:], 16)
    if up.startswith("0O"):
        return sign * int(t[2:], 8)
    if up.startswith("0B"):
        return sign * int(t[2:], 2)
    return sign * int(t, default_radix)

def eval_expr(expr: str, symbols: dict[str, int], pc: int, radix: int) -> int:
    expr = expr.strip()
    if "<" in expr or ">" in expr:
        # ??????? ???????? ????????? ?????? << ? >>, ???? ??? ?? ???????? ?????????? <...><...>
        expr_work = expr
        if "<<" in expr_work:
            expr_work = expr_work.replace("<<", "__ASM_SHL__")
        if ">>" in expr_work:
            expr_work = expr_work.replace(">>", "__ASM_SHR__")

        chars = list(expr_work)
        stack: list[int] = []
        pairs: list[tuple[int, int]] = []
        i = 0
        while i < len(chars):
            ch = chars[i]
            if ch == "<":
                stack.append(i)
            elif ch == ">":
                if stack:
                    open_i = stack.pop()
                    pairs.append((open_i, i))
                else:
                    break
            i += 1
        if stack:
            raise ValueError(f"Unbalanced angle brackets in expression: {expr!r}")
        if pairs:
            for open_i, close_i in pairs:
                chars[open_i] = "("
                chars[close_i] = ")"
            expr_work = "".join(chars).strip()
        expr_prot = expr_work.replace("<<", "__ASM_SHL__").replace(">>", "__ASM_SHR__")
        if "<" in expr_prot or ">" in expr_prot:
            raise ValueError(f"Unbalanced angle brackets in expression: {expr!r}")
        expr = expr_prot.replace("__ASM_SHL__", "<<").replace("__ASM_SHR__", ">>").strip()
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

    def repl_radix_literal(match: re.Match[str]) -> str:
        base_str = match.group(1)
        digits = match.group(2)
        base = int(base_str, 10)
        if base not in (2, 8, 10, 16):
            raise ValueError(f"RADIX_UNSUPPORTED:^R{base}#{digits}")
        try:
            val = int(digits, base)
        except ValueError as exc:
            raise ValueError(f"RADIX_INVALID:^R{base}#{digits}: {exc}") from exc
        return str(val)

    def repl_radix_malformed(match: re.Match[str]) -> str:
        raise ValueError(f"RADIX_INVALID:{match.group(0)}")

    expr = re.sub(r"\^R([0-9]+)#([0-9A-Za-z]+)", repl_radix_literal, expr, flags=re.I)
    expr = re.sub(r"\^R[^\s,;)+\]]*", repl_radix_malformed, expr, flags=re.I)
    expr = re.sub(r"\^B([01]+)", lambda m: str(int(m.group(1), 2)), expr, flags=re.I)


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
        if tok == "$":
            return str(pc)
        if re.fullmatch(r"\d+\$", tok):
            for key in (f"__LOCAL_{tok}", f"LOC_{tok}", tok):
                if key in symbols:
                    return str(symbols[key])
        raise KeyError(f"Unknown symbol: {tok}")

    expr_clean = expr.split(";", 1)[0].strip()
    expr_clean = re.sub(r"\\+\s*$", "", expr_clean)
    py_expr = re.sub(r"\b[A-Za-z_$][A-Za-z0-9_$]*\.?|\.", repl_tok, expr_clean)
    py_expr = re.sub(r"!+", lambda m: "~" * len(m.group(0)), py_expr)
    py_expr = py_expr.replace("\\", "")
    if re.search(r"\b[0-9A-Fa-f]+\s+[0-9A-Fa-f]+\b", py_expr):
        raise ValueError(f"Bad expression {expr!r} -> {py_expr!r}: missing separator")
    py_expr = re.sub(r"(?<![0-9A-Za-z_])0+([0-9]+)", lambda m: m.group(1), py_expr)
    if "?" in py_expr:
        raise ValueError(f"Unexpanded macro counter or invalid token in expression: {expr!r}")
    if not py_expr.strip():
        raise ValueError(f"Empty expression: {expr!r}")
    def _eval_py_expr(expr_str: str):
        return eval(expr_str, {"__builtins__": {}}, {})
    try:
        val = _eval_py_expr(py_expr)
    except (SyntaxError, ZeroDivisionError, OverflowError, TypeError) as exc:
        raise ValueError(f"Bad expression {expr!r} -> {py_expr!r}: {exc}") from exc
    try:
        return int(val)
    except TypeError as exc:
        raise ValueError(f"Non-integer expression {expr!r} -> {val!r}: {exc}") from exc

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


_PREPROC_MDELETE_ERRORS: list[dict] = []

def preprocess(lines: list[str], base_dir: Path | None = None, depth: int = 0, macros: dict | None = None, mdelete_errors: list[dict] | None = None) -> list[str]:
    if depth > 32:
        raise RecursionError("Macro/INCLUDE nesting depth exceeded")
    if macros is None:
        macros = {}
    out: list[str] = []
    seq = 0
    i = 0

    def expand_body(body: list[str], bindings: dict[str, str], local_id: int, narg: int = 0, pos_args: list[str] | None = None) -> list[str]:
        expanded: list[str] = []
        norm_bindings = {k.upper(): v for k, v in bindings.items() if k}
        ordered = sorted(norm_bindings.items(), key=lambda kv: -len(kv[0]))
        def _ntype_code(val: str) -> str:
            s = val.strip()
            if not s:
                return "0"
            if s.upper() in REG_MAP:
                return "3"
            if re.fullmatch(r"[+-]?[0-9]+\.?", s):
                return "1"
            if s.startswith("'") or s.startswith('"'):
                return "2"
            return "5"

        for raw in body:
            # --- .MEXIT early exit ---
            _mexit_check = strip_comment(raw).strip()
            if ':' in _mexit_check and not _mexit_check.lstrip().startswith('.'):
                _lbl_m, _rest_m = _mexit_check.split(':', 1)
                if _lbl_m.strip() and not any(ch.isspace() for ch in _lbl_m.strip()):
                    _mexit_check = _rest_m.strip()
            if _mexit_check and _mexit_check.split(None, 1)[0].upper() == '.MEXIT':
                break
            line = raw
            line = re.sub(r"\\NARG(?![A-Za-z0-9_$])", str(narg), line, flags=re.I)
            def _repl_npos(m: re.Match[str]) -> str:
                idx_p = int(m.group(1)) - 1
                if pos_args and 0 <= idx_p < len(pos_args):
                    return pos_args[idx_p]
                return m.group(0)
            line = re.sub(r"\\N([1-9][0-9]*)(?![A-Za-z0-9_$])", _repl_npos, line, flags=re.I)
            line = re.sub(r"\\N(?![A-Za-z0-9_$])", str(narg), line, flags=re.I)
            line = line.replace(r"\?", str(local_id))
            # ????????????? ??????????? ????? ???????????? (??? ????????? ?????????? ????????)
            _code_part, _sep_part, _cmt_part = line.partition(";")
            _placeholders: dict[str, str] = {}
            _ph_idx = 0

            def _put_ph(val: str) -> str:
                nonlocal _ph_idx
                key = f"\x00MPRM{_ph_idx}\x00"
                _ph_idx += 1
                _placeholders[key] = val
                return key

            if ordered:
                _keys_pat = "|".join(re.escape(k) for k, _ in ordered)
                _param_re = re.compile(
                    rf"\\'?(?:{_keys_pat})(?![A-Za-z0-9_$])|(?<![A-Za-z0-9_$])(?:{_keys_pat})'?(?![A-Za-z0-9_$])",
                    flags=re.I,
                )

                def _sub_param(match: re.Match[str]) -> str:
                    tok = match.group(0)
                    raw_key = tok.lstrip("\\").rstrip("'").upper()
                    if raw_key in norm_bindings:
                        return _put_ph(norm_bindings[raw_key])
                    return tok

                _code_part = _param_re.sub(_sub_param, _code_part)

            line = _code_part + _sep_part + _cmt_part
            # --- restore macro param placeholders ---
            if _placeholders:
                for _ph_k, _ph_v in _placeholders.items():
                    line = line.replace(_ph_k, _ph_v)
            line = re.sub(r"\\$", f"L{local_id}_", line)
            line = re.sub(r"([A-Za-z0-9_$])'(?=[A-Za-z0-9_$])", r"\1", line)
            line = re.sub(r"(?<![A-Za-z0-9_])([0-9]+)\$", rf"L{local_id}_\1", line)
            def _resolve_macro_arg(m: re.Match[str]) -> str:
                raw = (
                    m.group(1)
                    if m.group(1) is not None
                    else (m.group(2) if m.group(2) is not None else (m.group(3) or ""))
                )
                arg = unwrap_angle(raw)
                arg = norm_bindings.get(arg.upper(), arg)
                if len(arg) >= 2 and arg[0] == arg[-1] and arg[0] in ('"', "'"):
                    arg = arg[1:-1]
                return arg

            def _repl_nchr(m: re.Match[str]) -> str:
                return str(len(_resolve_macro_arg(m)))

            def _repl_ntype(m: re.Match[str]) -> str:
                return _ntype_code(_resolve_macro_arg(m))

            arg_pat = r'(?:<([^>]*)>|"([^"]*)"|([A-Za-z0-9_$.+-]+))'
            line = re.sub(rf"\.NCHR\s+{arg_pat}", _repl_nchr, line, flags=re.I)
            line = re.sub(rf"\.NTYPE\s+{arg_pat}", _repl_ntype, line, flags=re.I)
            expanded.append(line)
        return preprocess(expanded, base_dir=base_dir, depth=depth + 1, macros=macros)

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
            out.extend(preprocess(inc_lines, base_dir=inc_path.parent, depth=depth + 1, macros=macros))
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
            try:
                count = parse_number(rest, 8)
            except Exception:
                count = int(eval_expr(rest, {}, 0, 8))
            body, i = collect_block(lines, i + 1, (".REPT", ".IRP", ".IRPC"), ".ENDR")
            if prep_label:
                out.append(prep_label)
            for _ in range(max(0, count)):
                seq += 1
                out.extend(expand_body(body, {}, seq))
            continue

        def _split_irp_items(raw_items: list[str]) -> list[str]:
            if len(raw_items) == 1:
                s = raw_items[0].strip()
                if len(s) >= 2 and s.startswith("<") and s.endswith(">"):
                    inner = s[1:-1]
                    parts: list[str] = []
                    buf: list[str] = []
                    depth = 0
                    in_quote = False
                    for ch in inner:
                        if ch == '"':
                            in_quote = not in_quote
                            buf.append(ch)
                        elif not in_quote and ch == "<":
                            depth += 1
                            buf.append(ch)
                        elif not in_quote and ch == ">":
                            depth = max(0, depth - 1)
                            buf.append(ch)
                        elif not in_quote and depth == 0 and ch == ",":
                            parts.append("".join(buf).strip())
                            buf.clear()
                        else:
                            buf.append(ch)
                    if buf or inner.strip():
                        parts.append("".join(buf).strip())
                    return [unwrap_angle(x) for x in parts if x.strip()]
            return [unwrap_angle(x) for x in raw_items]
        if head == ".IRP":
            args = split_operands(rest)
            sym = args[0].strip()
            items = _split_irp_items(args[1:])
            body, i = collect_block(lines, i + 1, (".REPT", ".IRP", ".IRPC"), ".ENDR")
            if prep_label:
                out.append(prep_label)
            for item in items:
                seq += 1
                out.extend(expand_body(body, {sym: item}, seq))
            continue

        if head == ".IRPC":
            args = split_operands(rest)
            sym = args[0].strip() if args else ""
            raw_chars = args[1].strip() if len(args) > 1 else ""
            if len(raw_chars) >= 2 and raw_chars[0] == raw_chars[-1] and raw_chars[0] in ("\"", "'"):
                raw_chars = raw_chars[1:-1]
            chars = unwrap_angle(raw_chars)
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
                raw_args = split_operands(c_parts[1]) if len(c_parts) > 1 else []
                if any(a.strip().startswith("=") for a in raw_args):
                    if label_prefix:
                        out.append(label_prefix)
                    out.append(f".ERROR Malformed macro keyword arg: {call_line}")
                    i += 1
                    continue
                param_names = [str(pn).strip().upper() for pn, _ in macro.params]
                param_defs = {str(pn).strip().upper(): (pd or '').strip() for pn, pd in macro.params}
                bindings: dict[str, str] = {k: v for k, v in param_defs.items()}
                pos_idx = 0
                narg_cnt = 0
                pos_args: list[str] = []
                expanded_args: list[str] = []
                for raw_a in raw_args:
                    s_a = raw_a.strip()
                    if len(s_a) >= 2 and s_a.startswith("<") and s_a.endswith(">") and "=" in s_a:
                        inner = s_a[1:-1]
                        # ????????? ?? ??????? ???????? ?????? ?????? <A=1, B=2>
                        depth = 0
                        in_q = False
                        buf: list[str] = []
                        parts: list[str] = []
                        for ch in inner:
                            if ch == "'":
                                in_q = not in_q
                                buf.append(ch)
                            elif not in_q and ch == "<":
                                depth += 1
                                buf.append(ch)
                            elif not in_q and ch == ">":
                                depth = max(0, depth - 1)
                                buf.append(ch)
                            elif not in_q and depth == 0 and ch == ",":
                                parts.append("".join(buf).strip())
                                buf.clear()
                            else:
                                buf.append(ch)
                        if buf or inner.strip():
                            parts.append("".join(buf).strip())
                        if parts and all("=" in x for x in parts):
                            expanded_args.extend(parts)
                            continue
                    expanded_args.append(s_a)

                for raw_a in expanded_args:
                    a_str = raw_a.strip()
                    if "=" in a_str and not a_str.startswith("<"):
                        k_raw, v_raw = [x.strip() for x in a_str.split("=", 1)]
                        k_up = re.sub(r"[^A-Za-z0-9_$.]", "", k_raw).upper()
                        v_clean = unwrap_angle(v_raw).strip()
                        if k_up in param_defs:
                            if v_clean != "":
                                bindings[k_up] = v_clean
                                narg_cnt += 1
                            else:
                                bindings[k_up] = param_defs[k_up]
                            continue
                    v_clean = unwrap_angle(a_str).strip()
                    pos_args.append(v_clean)
                    if v_clean != "":
                        narg_cnt += 1
                        if pos_idx < len(param_names):
                            bindings[param_names[pos_idx]] = v_clean
                    pos_idx += 1
                bindings['NARG'] = str(narg_cnt)
                if label_prefix:
                    out.append(label_prefix)
                seq += 1
                out.extend(expand_body(macro.body, bindings, seq, narg=narg_cnt, pos_args=pos_args))
                i += 1
                continue

        _m_strip = lines[i].split(";", 1)[0].strip()
        if _m_strip.upper().startswith(".MDELETE"):
            _m_parts = _m_strip.split(None, 1)
            if len(_m_parts) == 1 or not _m_parts[1].strip():
                if mdelete_errors is not None:
                    mdelete_errors.append({"line": lines[i], "flag": "E", "message": "Missing macro name for .MDELETE"})
            else:
                for _raw_nm in [x.strip() for x in _m_parts[1].split(",") if x.strip()]:
                    if not re.fullmatch(r"[A-Za-z_$.][A-Za-z0-9_$.]*", _raw_nm):
                        if mdelete_errors is not None:
                            mdelete_errors.append({"line": lines[i], "flag": "E", "message": f"Invalid macro name for .MDELETE: {_raw_nm}"})
                        continue
                    macros.pop(_raw_nm.upper(), None)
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
    pc_rel_base: int | None = None,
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
    s = re.sub(r"\)\s+\+$", ")+", s)
    if s.startswith("@(") and s.endswith(")+"):
        inner = s[2:-2].strip().upper()
        if inner not in REG_MAP:
            raise ValueError(f"Invalid register in indirect autoincrement: {op}")
        return 0o30 | REG_MAP[inner], []
    if s.endswith(")+") and "(" in s:
        inner = s[s.index("(") + 1 : -2].strip().upper()
        if inner not in REG_MAP:
            raise ValueError(f"Invalid register in autoincrement: {op}")
        return 0o20 | REG_MAP[inner], []
    if s.startswith("@-(") and s.endswith(")"):
        inner = s[3:-1].strip().upper()
        if inner not in REG_MAP:
            raise ValueError(f"Invalid register in indirect autodecrement: {op}")
        return 0o50 | REG_MAP[inner], []
    if s.startswith("-(") and s.endswith(")"):
        inner = s[2:-1].strip().upper()
        if inner not in REG_MAP:
            raise ValueError(f"Invalid register in autodecrement: {op}")
        return 0o40 | REG_MAP[inner], []
    if s.startswith("@") and "(" in s and s.endswith(")"):
        idx = s.index("(")
        inner = s[idx + 1 : -1].strip().upper()
        if inner not in REG_MAP:
            raise ValueError(f"Invalid register in indexed indirect: {op}")
        disp_expr = s[1:idx].strip()
        if not disp_expr:
            return 0o70 | REG_MAP[inner], []
        disp = eval_expr(disp_expr, symbols, pc + 2, radix) if pass_num == 2 else 0
        return 0o70 | REG_MAP[inner], [disp & 0xFFFF]
    if "(" in s and s.endswith(")"):
        idx = s.index("(")
        inner = s[idx + 1 : -1].strip().upper()
        if inner not in REG_MAP:
            raise ValueError(f"Invalid register in indexed operand: {op}")
        disp_expr = s[:idx].strip()
        if not disp_expr:
            return 0o10 | REG_MAP[inner], []
        if disp_expr == "-":
            raise ValueError(f"Invalid register in autodecrement: {op}")
        disp = eval_expr(disp_expr, symbols, pc + 2, radix) if pass_num == 2 else 0
        return 0o60 | REG_MAP[inner], [disp & 0xFFFF]
    if s.startswith("@"):
        target = eval_expr(s[1:], symbols, pc + 2, radix) if pass_num == 2 else 0
        base = (pc + 4) if pc_rel_base is None else pc_rel_base
        return 0o77, [(target - base) & 0xFFFF]
    if re.fullmatch(r"R\d+", s, flags=re.I) and s.upper() not in REG_MAP:
        raise ValueError(f"Invalid register: {op}")
    target = eval_expr(s, symbols, pc + 2, radix) if pass_num == 2 else 0
    base = (pc + 4) if pc_rel_base is None else pc_rel_base
    return 0o67, [(target - base) & 0xFFFF]



def _fmt_undef_msg(exc: Exception) -> str:
    msg = str(exc).strip()
    while len(msg) >= 2 and msg[0] == msg[-1] and msg[0] in ("'", '"'):
        msg = msg[1:-1].strip()
    while True:
        nxt = re.sub(r"^(?:Unknown symbol:\s*)+", "", msg).strip()
        nxt = re.sub(r"^['\"]+|['\"]+$", "", nxt).strip()
        if nxt == msg:
            break
        msg = nxt
    return f"Unknown symbol: {msg}"


def _expand_macro_def_v3(macro_def, args: list[str], macros: dict, depth: int = 0) -> list[str]:
    # nested_macro_fix_v3
    raw_body = list(getattr(macro_def, "body", getattr(macro_def, "lines", [])))
    if depth > 8:
        return raw_body
    params = list(getattr(macro_def, "params", getattr(macro_def, "args", [])))
    mapping: dict[str, str] = {}
    for i, raw_p in enumerate(params):
        if isinstance(raw_p, (tuple, list)):
            name = str(raw_p[0]).strip()
            default = "" if len(raw_p) < 2 or raw_p[1] is None else str(raw_p[1]).strip()
        else:
            ps = str(raw_p).strip()
            if "=" in ps:
                name, default = [part.strip() for part in ps.split("=", 1)]
            else:
                name, default = ps, ""
        name = re.sub(r"[^A-Za-z0-9_$.]", "", name)
        arg_val = unwrap_angle(args[i]).strip() if i < len(args) else ""
        val = arg_val if arg_val != "" else default
        if name:
            mapping[name.upper()] = val
    narg = str(sum(1 for a in args if unwrap_angle(a).strip()))
    ordered = sorted(mapping.items(), key=lambda kv: -len(kv[0]))
    out: list[str] = []
    for line in raw_body:
        cur = line
        for name, val in ordered:
            cur = re.sub(rf"(?<![A-Za-z0-9_$]){re.escape(name)}'(?![A-Za-z0-9_$])", val, cur, flags=re.I)
            cur = re.sub(rf"(?<![A-Za-z0-9_$]){re.escape(name)}(?![A-Za-z0-9_$])", val, cur, flags=re.I)
        cur = re.sub(r"NARG", narg, cur, flags=re.I)
        cur = re.sub(r"\\$", f"L{depth}_", cur)
        stripped = cur.strip()
        head = stripped.split(None, 1)[0].upper() if stripped else ""
        if head in macros and not stripped.startswith("."):
            rest = stripped.split(None, 1)[1] if len(stripped.split(None, 1)) > 1 else ""
            sub_args = [unwrap_angle(a) for a in split_operands(rest)] if rest else []
            out.extend(_expand_macro_def_v3(macros[head], sub_args, macros, depth + 1))
        else:
            out.append(cur)
    return out


def _extract_quoted_bytes(op: str) -> bytes | None:
    s = op.strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        inner = s[1:-1]
        return inner.encode("ascii", errors="replace")
    return None


def _validate_macro_concat_lines(source: str) -> list[dict]:
    errs = []
    in_macro = False
    for raw_ln in source.splitlines():
        up = raw_ln.strip().upper()
        if up.startswith(".MACRO"):
            in_macro = True
            continue
        if up.startswith(".ENDM"):
            in_macro = False
            continue
        if in_macro and "'" in raw_ln:
            if re.search(r"(?:^|[\s,;(])'[A-Za-z_.$]", raw_ln) or re.search(r"[A-Za-z0-9_.$]'(?:\s|:|,|;|$)", raw_ln):
                errs.append({"line": raw_ln.strip(), "flag": "E", "message": "MACRO_CONCAT_BAD_QUOTE: invalid apostrophe concatenation"})
    return errs


def span_kind_at(spans: list[tuple[int, int, str]] | None, addr: int, default: str = "CODE") -> str:
    if not spans:
        return default
    for start, end, kind in spans:
        if start <= addr < end:
            return kind
    return default

def assemble_program(source: str, base_dir: Path | None = None, warnings_as_errors: bool = False, fail_on_flags: tuple[str, ...] = ()) -> dict:
    _all_section_spans: dict[int, list[tuple[int, int, str]]] = {}
    _emit_kind: list[str] = ["CODE"]
    preprocess_error: str | None = None
    try:
        _preproc_macros: dict = {}
        _mdelete_errors: list[dict] = []
        lines = preprocess(source.splitlines(), base_dir=base_dir, macros=_preproc_macros, mdelete_errors=_mdelete_errors)
    except (RecursionError, ValueError) as exc:
        if isinstance(exc, ValueError) and "Unclosed block, expected " not in str(exc):
            raise
        preprocess_error = str(exc)
        lines = []
    symbols: dict[str, int] = {}
    start_addr: int | None = None
    sections: dict[str, SectionBuffer] = {}
    order: list[str] = []
    pass_errors: list[dict] = []
    globals_set: set[str] = set()
    weaks_set: set[str] = set()
    if preprocess_error:
        pass_errors.append({'line': '<preprocess>', 'flag': 'E', 'message': preprocess_error})

    def _rad50_code(ch: str) -> int:
        c = ch.upper()
        if c == " ": return 0
        if "A" <= c <= "Z": return ord(c) - ord("A") + 1
        if c == "$": return 27
        if c == ".": return 28
        if "0" <= c <= "9": return ord(c) - ord("0") + 30
        return 0

    def _parse_quoted_items(raw: str) -> tuple[list[str], bool]:
        items: list[str] = []
        i, n = 0, len(raw)
        while i < n:
            while i < n and raw[i] in " ,\t":
                i += 1
            if i >= n: break
            if raw[i] != '"':
                i += 1
                continue
            i += 1
            start = i
            while i < n and raw[i] != '"':
                i += 1
            if i >= n:
                return items, False
            items.append(raw[start:i])
            i += 1
        return items, True

    def run_pass(pass_num: int) -> None:
        _all_section_spans.clear()
        _emit_kind[0] = "CODE"
        nonlocal start_addr
        sections.clear()
        order.clear()
        if pass_num == 1:
            pass_errors.clear()
        cur_name = ".MAIN"
        sections[cur_name] = SectionBuffer(name=cur_name, is_abs=False, base=0, pc=0)
        order.append(cur_name)
        radix = 8
        cond_stack: list[tuple[bool, bool]] = []  # (active, seen_true)
        sec_stack: list[tuple[str, int]] = []
        rem_delim: str = ""
        local_gen = 0

        def is_active() -> bool:
            return all(a for a, _ in cond_stack)

        def cur_sec() -> SectionBuffer:
            return sections[cur_name]

        section_spans_map: dict[int, list[tuple[int, int, str]]] = {}

        def _record_span(sec_obj: object, start: int, size: int, kind: str) -> None:
            if size <= 0 or pass_num != 2:
                return
            bucket = _all_section_spans.setdefault(id(sec_obj), [])
            k = (kind or "CODE").upper()
            end = start + size
            if bucket and bucket[-1][2] == k and bucket[-1][1] == start:
                prev_start, _, _ = bucket[-1]
                bucket[-1] = (prev_start, end, k)
            else:
                bucket.append((start, end, k))

        def emit_word(w: int, src_line: str = "", kind: str | None = None) -> None:
            sec = cur_sec()
            addr = sec.pc
            raw = (w & 0xFFFF).to_bytes(2, "little")
            sec.data.extend(raw)
            sec.pc += 2
            _record_span(sec, addr, 2, kind if kind is not None else _emit_kind[0])
            if pass_num == 2:
                sec.listing.append((addr, raw, src_line))

        def emit_byte(b: int, src_line: str = "", kind: str | None = None) -> None:
            sec = cur_sec()
            addr = sec.pc
            raw = bytes([b & 0xFF])
            sec.data.extend(raw)
            sec.pc += 1
            _record_span(sec, addr, 1, kind if kind is not None else _emit_kind[0])
            if pass_num == 2:
                sec.listing.append((addr, raw, src_line))
            sec.pc = (sec.pc + 1) & 0xFFFF

        for raw_line in lines:
            clean = strip_comment(raw_line).strip()
            if not clean:
                continue

            if rem_delim:
                if rem_delim in raw_line:
                    rem_delim = ""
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
                    if cond_stack:
                        cond_stack.pop()
                    else:
                        if pass_num == 2:
                            err_line = locals().get("line", locals().get("clean", ""))
                            pass_errors.append({"line": err_line, "flag": "Z", "message": "Unmatched .ENDC"})
                    continue
                parent_active = is_active()
                if not parent_active:
                    cond_stack.append((False, True))
                    continue
                if head == ".IFT":
                    prev_ok = cond_stack[-1][1] if cond_stack else False
                    cond_stack.append((prev_ok, prev_ok))
                elif head == ".IFF":
                    if cond_stack:
                        prev_active, prev_ok = cond_stack[-1]
                        cond_stack[-1] = (prev_active and (not prev_ok), prev_ok)
                    else:
                        if pass_num == 2:
                            err_line = locals().get("line", locals().get("clean", ""))
                            pass_errors.append({"line": err_line, "flag": "Z", "message": "Unmatched .IFF"})
                elif head == ".IFTF":
                    cond_stack.append((True, True))
                elif head == ".IFDEF":
                    ok = rest.strip() in symbols
                    cond_stack.append((ok, ok))
                elif head == ".IFNDEF":
                    ok = rest.strip() not in symbols
                    cond_stack.append((ok, ok))
                else:
                    cond_parts = [x.strip() for x in rest.split(",")] if rest else []
                    cond_name = cond_parts[0].upper() if cond_parts else ""
                    cond_map = {
                        "EQ": "EQ", "Z": "EQ",
                        "NE": "NE", "NZ": "NE",
                        "GT": "GT", "G": "GT",
                        "LT": "LT", "L": "LT",
                        "GE": "GE",
                        "LE": "LE",
                        "DF": "DF",
                        "NDF": "NDF",
                        "B": "B",
                        "NB": "NB",
                        "IDN": "IDN",
                        "DIF": "DIF",
                    }
                    if head == ".IF" and cond_name in cond_map and len(cond_parts) >= 2:
                        op = cond_map[cond_name]
                        a1 = cond_parts[1]
                        a2 = cond_parts[2] if len(cond_parts) >= 3 else ""
                        if op == "DF":
                            ok = a1 in symbols
                        elif op == "NDF":
                            ok = a1 not in symbols
                        elif op == "B":
                            ok = (a1 == "")
                        elif op == "NB":
                            ok = (a1 != "")
                        elif op in ("IDN", "DIF"):
                            same = (a1 == a2)
                            ok = same if op == "IDN" else (not same)
                        else:
                            try:
                                v1 = eval_expr(a1, symbols, cur_sec().pc, radix)
                                v2 = eval_expr(a2, symbols, cur_sec().pc, radix) if a2 != "" else 0
                                if v1 >= 0x8000:
                                    v1 -= 0x10000
                                if v2 >= 0x8000:
                                    v2 -= 0x10000
                                if op == "EQ":
                                    ok = (v1 == v2)
                                elif op == "NE":
                                    ok = (v1 != v2)
                                elif op == "GT":
                                    ok = (v1 > v2)
                                elif op == "LT":
                                    ok = (v1 < v2)
                                elif op == "GE":
                                    ok = (v1 >= v2)
                                else:
                                    ok = (v1 <= v2)
                            except ValueError as exc:
                                if pass_num == 2:
                                    err_line = locals().get("line", rest)
                                    pass_errors.append({"line": err_line, "flag": "E", "message": str(exc)})
                                cond_stack.append((False, False))
                                continue
                            except KeyError as exc:
                                if pass_num == 2:
                                    err_txt = str(exc).strip("'")
                                    if err_txt.startswith("Unknown symbol:"):
                                        err_txt = err_txt.removeprefix("Unknown symbol:").strip()
                                    pass_errors.append({"line": clean, "flag": "U", "message": f"Unknown symbol in {head}: {err_txt}"})
                                cond_stack.append((False, False))
                                continue
                        cond_stack.append((ok, ok))
                        continue
                    try:
                        try:
                            val = eval_expr(rest, symbols, cur_sec().pc, radix)
                        except ValueError as exc:
                            if pass_num == 2:
                                err_line = locals().get("line", rest)
                                pass_errors.append({"line": err_line, "flag": "E", "message": str(exc)})
                            cond_stack.append((False, False))
                            continue
                    except KeyError as exc:
                        if pass_num == 2:
                            err_txt = str(exc).strip("'")
                            if err_txt.startswith("Unknown symbol:"):
                                err_txt = err_txt.removeprefix("Unknown symbol:").strip()
                            pass_errors.append({"line": clean, "flag": "U", "message": f"Unknown symbol in {head}: {err_txt}"})
                        cond_stack.append((False, False))
                        continue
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
                    if re.fullmatch(r"\d+\$", lbl):
                        symbols[f"__L{local_gen}_{lbl}"] = cur_sec().pc & 0xFFFF
                    else:
                        local_gen += 1
                        symbols[lbl] = cur_sec().pc & 0xFFFF
                line = after.strip()
                if not line:
                    break
            if not line:
                continue

            _active_macros = locals().get("active_macro_names") or set(_preproc_macros.keys()) if "_preproc_macros" in locals() else set()
            _kw_eq = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)\s+=\s*([^=].*)$", line)
            if _kw_eq and _kw_eq.group(1).upper() in _active_macros:
                if pass_num == 2:
                    pass_errors.append({"line": line, "flag": "E", "message": f"Malformed macro keyword arg: {line}"})
                continue
            assign = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)\s*={1,2}\s*(.+)$", line)
            if assign:
                name, expr = assign.group(1), assign.group(2)
                if name == ".":
                    try:
                        cur_sec().pc = eval_expr(expr, symbols, cur_sec().pc, radix) & 0xFFFF
                    except KeyError as exc:
                        if pass_num == 2:
                            err_txt = str(exc).strip().strip("'")
                            pass_errors.append({"line": line, "flag": "U", "message": f"Unknown symbol in .: {err_txt}"})
                else:
                    try:
                        val = eval_expr(expr, symbols, cur_sec().pc, radix) if pass_num == 2 or "." not in expr else cur_sec().pc
                        symbols[name] = val & 0xFFFF
                    except KeyError as exc:
                        if pass_num == 2:
                            err_txt = str(exc).strip().strip("'")
                            pass_errors.append({"line": line, "flag": "U", "message": f"Unknown symbol in {name}: {err_txt}"})
                continue

            set_match = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)\s+(?:\.SET|\.EQU|\.ASSIGN)\s+(.+)$", line, flags=re.I)
            if set_match:
                sym_name = set_match.group(1).strip()
                sym_expr = set_match.group(2).strip()
                try:
                    val = eval_expr(sym_expr, symbols, cur_sec().pc, radix)
                    symbols[sym_name] = val
                    symbols[sym_name.upper()] = val
                except KeyError:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "U", "message": f"Unknown symbol in .SET: {sym_expr}"})
                continue
            parts = line.split(None, 1)
            _emit_kind[0] = "CODE"
            mnem = parts[0].upper()
            rest = parts[1].strip() if len(parts) > 1 else ""
            ops = split_operands(rest) if rest else []

            if mnem == ".RADIX":
                r_tok = ops[0].strip().rstrip(".")
                radix = int(r_tok, 10)
            elif mnem == ".ASECT":
                if any(x.strip() for x in ops) and pass_num == 2:
                    pass_errors.append({"line": line, "flag": "E", "message": "Unexpected operand for .ASECT"})
                cur_name = ".ASECT"
                if cur_name not in sections:
                    sections[cur_name] = SectionBuffer(name=cur_name, is_abs=True, base=0, pc=0)
                    order.append(cur_name)
                sections[cur_name].pc = 0
            elif mnem == ".ASORG":
                cur_name = ".ASORG"
                if cur_name not in sections:
                    sections[cur_name] = SectionBuffer(name=cur_name, is_abs=True, base=0, pc=0)
                    order.append(cur_name)
                if ops:
                    try:
                        addr = eval_expr(ops[0], symbols, sections[cur_name].pc, radix) & 0xFFFF
                        sections[cur_name].pc = addr
                    except KeyError:
                        if pass_num == 2:
                            pass_errors.append({"line": line, "flag": "U", "message": f"Unknown symbol: {ops[0].strip()}"})
                    except ValueError as exc:
                        if pass_num == 2:
                            pass_errors.append({"line": line, "flag": "E", "message": str(exc)})
                else:
                    sections[cur_name].pc = 0
            elif mnem in (".CSECT", ".PSECT", ".DSECT"):
                is_dsect = (mnem == ".DSECT")
                flat_parts = []
                for op in (ops or []):
                    for part in str(op).split(","):
                        tok = part.strip().upper()
                        if tok:
                            flat_parts.append(tok)
                sec_name = flat_parts[0] if flat_parts else mnem
                attrs = set(flat_parts[1:])
                if pass_num == 2:
                    for a_flag, b_flag in (("RO", "RW"), ("REL", "ABS"), ("OVR", "CON"), ("GBL", "LCL")):
                        if a_flag in attrs and b_flag in attrs:
                            pass_errors.append({
                                "line": line,
                                "flag": "E",
                                "message": f"Conflicting {mnem} attributes: {a_flag} and {b_flag}",
                            })
                if sec_name not in sections:
                    base_pc = sections[cur_name].pc if cur_name in sections else 0
                    sections[sec_name] = SectionBuffer(name=sec_name, is_abs=False, is_dsect=is_dsect, base=base_pc, pc=0)
                    order.append(sec_name)
                else:
                    sections[sec_name].is_dsect = is_dsect
                cur_name = sec_name
            elif mnem == ".SAVE":
                if any(x.strip() for x in ops) and pass_num == 2:
                    pass_errors.append({"line": line, "flag": "E", "message": "Unexpected operand for .SAVE"})
                if len(sec_stack) >= 64:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "Q", "message": "Section stack overflow (.SAVE depth > 64)"})
                else:
                    sec_stack.append((cur_name, cur_sec().pc))
            elif mnem == ".RESTORE":
                if any(x.strip() for x in ops) and pass_num == 2:
                    pass_errors.append({"line": line, "flag": "E", "message": "Unexpected operand for .RESTORE"})
                if sec_stack:
                    cur_name, restored_pc = sec_stack.pop()
                    if cur_name not in sections:
                        sections[cur_name] = SectionBuffer(name=cur_name, is_abs=False, base=0, pc=restored_pc)
                        order.append(cur_name)
                    else:
                        sections[cur_name].pc = restored_pc
                elif pass_num == 2:
                    pass_errors.append({"line": line, "flag": "E", "message": "Unmatched .RESTORE"})
            elif mnem in (".CROSS", ".NOCROSS"):
                if ops and any(tok.strip() for tok in ops) and pass_num == 2:
                    pass_errors.append({"line": line, "flag": "E", "message": f"Unexpected operand for {mnem}"})
            elif mnem in (".ENABL", ".DSABL"):
                raw_opts = ",".join(ops) if ops else ""
                opts_list = [o.strip().upper() for o in raw_opts.split(",") if o.strip()]
                if not opts_list and pass_num == 2:
                    pass_errors.append({"line": line, "flag": "E", "message": f"Missing option for {mnem}"})
                for opt in opts_list:
                    if opt not in ENABL_DEFAULTS and pass_num == 2:
                        pass_errors.append({"line": line, "flag": "E", "message": f"Unknown {mnem} option: {opt}"})
            elif mnem == ".REM":
                rest = line.split(mnem, 1)[1].lstrip() if mnem in line.upper() else ""
                delim = rest[:1]
                if not delim:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "E", "message": "Missing delimiter for .REM"})
                elif rest.count(delim) < 2:
                    rem_delim = delim
                continue
            elif mnem == ".WEAK":
                _w_ops = [x.strip() for x in ops if x.strip()]
                if not _w_ops and pass_num == 2:
                    pass_errors.append({"line": line, "flag": "E", "message": "Missing symbol for .WEAK"})
                for _tok in _w_ops:
                    if not re.fullmatch(r"[A-Za-z_$.][A-Za-z0-9_$.]*", _tok):
                        if pass_num == 2:
                            pass_errors.append({"line": line, "flag": "E", "message": f"Invalid symbol for .WEAK: {_tok}"})
                        continue
                    _sym = _tok.upper()
                    weaks_set.add(_sym)
                    if _sym not in symbols:
                        symbols.setdefault(_sym, 0)
                    if pass_num == 2 and _sym in globals_set:
                        pass_errors.append({"line": line, "flag": "W", "message": f"Symbol declared both .GLOBL and .WEAK: {_sym}"})
                continue
            elif mnem == ".MDELETE":
                if not ops and pass_num == 2:
                    pass_errors.append({"line": line, "flag": "E", "message": "Missing macro name for .MDELETE"})
                elif pass_num == 2:
                    for _tok in [x.strip() for x in ops if x.strip()]:
                        if _tok.startswith("#") or not re.fullmatch(r"[A-Za-z_$.][A-Za-z0-9_$.]*", _tok):
                            pass_errors.append({"line": line, "flag": "E", "message": f"Invalid macro name for .MDELETE: {_tok}"})
                            continue
                        _nm = _tok.upper()
                        if _nm in deleted_macros:
                            pass_errors.append({"line": line, "flag": "E", "message": f"Deleted macro: {_nm}"})
            elif mnem == ".RAD50":
                _emit_kind[0] = "DATA"
                raw_ops = line.split(".RAD50", 1)[1] if ".RAD50" in line.upper() else ",".join(ops)
                s_rad = raw_ops.strip()
                items, ok = _parse_quoted_items(s_rad)
                if not items and s_rad:
                    delim = s_rad[0]
                    if not delim.isalnum() and delim not in '"+- \t':
                        end = s_rad.find(delim, 1)
                        items, ok = ([s_rad[1:end]], True) if end != -1 else ([], False)
                if not ok:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "E", "message": "Unterminated string in .RAD50"})
                elif not items:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "E", "message": "Missing operand for .RAD50"})
                else:
                    for s in items:
                        padded = s + (" " * ((3 - len(s) % 3) % 3))
                        for k in range(0, len(padded), 3):
                            w = ((_rad50_code(padded[k]) * 40 + _rad50_code(padded[k+1])) * 40 + _rad50_code(padded[k+2])) & 0xFFFF
                            emit_word(w, line)
            elif mnem == ".PACKED":
                _emit_kind[0] = "DATA"
                raw_ops = line.split(".PACKED", 1)[1] if ".PACKED" in line.upper() else ",".join(ops)
                items, ok = _parse_quoted_items(raw_ops)
                if not ok:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "E", "message": "Unterminated string in .PACKED"})
                elif not items:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "E", "message": "Missing operand for .PACKED"})
                else:
                    for s in items:
                        b = s.encode("latin-1", errors="replace")
                        if len(b) & 1:
                            b += b"\x00"
                        for k in range(0, len(b), 2):
                            emit_word(b[k] | (b[k+1] << 8), line)
            elif mnem == ".IIF":
                _emit_kind[0] = "CODE"
                tail = line.split(".IIF", 1)[1].strip() if ".IIF" in line.upper() else ""
                parts = [x.strip() for x in tail.split(",")]
                if len(parts) < 3:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "E", "message": "Malformed .IIF directive"})
                else:
                    cond = parts[0].upper()
                    cond_ok = False
                    if cond in ("DF", "NDF"):
                        sym = parts[1].strip().upper()
                        exists = sym in symbols
                        cond_ok = exists if cond == "DF" else not exists
                        stmt = ",".join(parts[2:]).strip()
                    elif cond in ("B", "NB"):
                        is_blank = (parts[1].strip() == "")
                        cond_ok = is_blank if cond == "B" else (not is_blank)
                        stmt = ",".join(parts[2:]).strip()
                    elif cond in ("EQ", "NE", "LT", "LE", "GT", "GE", "IDN", "DIF"):
                        _mnems = {"NOP", "CLC", "SEC", "CLR", "TST", "INC", "DEC", "MOV", "ADD", "SUB", "CMP", "BIC", "BIS"}
                        _p2_head = parts[2].strip().split(None, 1)[0].upper() if len(parts) >= 3 else ""
                        if cond in ("IDN", "DIF") and len(parts) >= 4 and _p2_head in _mnems:
                            a, b_tok = parts[1], ""
                            stmt = ",".join(parts[2:]).strip()
                        elif len(parts) >= 4:
                            a, b_tok = parts[1], parts[2]
                            stmt = ",".join(parts[3:]).strip()
                        else:
                            a, b_tok = parts[1], "0"
                            stmt = parts[2].strip()
                        if cond in ("IDN", "DIF"):
                            cond_ok = (a == b_tok) if cond == "IDN" else (a != b_tok)
                        else:
                            try:
                                va = eval_expr(a, symbols, cur_sec().pc, radix)
                                vb = eval_expr(b_tok, symbols, cur_sec().pc, radix)
                                cond_ok = {
                                    "EQ": va == vb, "NE": va != vb, "LT": va < vb,
                                    "LE": va <= vb, "GT": va > vb, "GE": va >= vb,
                                }[cond]
                            except Exception:
                                cond_ok = False
                    else:
                        if pass_num == 2:
                            pass_errors.append({"line": line, "flag": "E", "message": f"Unsupported .IIF condition: {cond}"})
                        stmt = ""
                    if cond_ok and stmt:
                        sub_parts = stmt.split(None, 1)
                        sub_mnem = sub_parts[0].upper()
                        sub_ops = [x.strip() for x in sub_parts[1].split(",")] if len(sub_parts) > 1 else []
                        if sub_mnem == "NOP":
                            emit_word(0x0001, line)
                        elif sub_mnem == "CLC":
                            emit_word(0x000A, line)
                        elif sub_mnem == "SEC":
                            emit_word(0x000B, line)
                        elif sub_mnem in ("CLR", "TST", "INC", "DEC") and len(sub_ops) == 1:
                            emit_word(0x0A00, line)
                        elif sub_mnem in ("MOV", "ADD", "SUB", "CMP", "BIC", "BIS") and len(sub_ops) == 2:
                            emit_word(0x1000, line)
                        elif sub_mnem == ".WORD":
                            for tok in sub_ops:
                                try:
                                    emit_word(eval_expr(tok, symbols, cur_sec().pc, radix) & 0xFFFF, line)
                                except Exception:
                                    emit_word(0, line)
                        elif sub_mnem == ".BYTE":
                            for tok in sub_ops:
                                try:
                                    emit_byte(eval_expr(tok, symbols, cur_sec().pc, radix) & 0xFF, line)
                                except Exception:
                                    emit_byte(0, line)
                        elif pass_num == 2:
                            pass_errors.append({"line": line, "flag": "E", "message": f"Unsupported mnemonic: {sub_mnem}"})
            elif mnem in (".TITLE", ".SBTTL", ".MEXIT"):
                pass
            elif mnem == ".EVEN":
                if cur_sec().pc & 1:
                    emit_byte(0, line)
            elif mnem == ".ODD":
                if any(x.strip() for x in ops) and pass_num == 2:
                    pass_errors.append({"line": line, "flag": "E", "message": "Unexpected operand for .ODD"})
                if not (cur_sec().pc & 1):
                    emit_byte(0, line)
            elif mnem == ".END":
                if ops and pass_num == 2:
                    try:
                        start_addr = eval_expr(ops[0], symbols, cur_sec().pc, radix) & 0xFFFF
                    except KeyError:
                        start_addr = 0
                break
            elif mnem == ".WORD":
                _emit_kind[0] = "DATA"
                for op in ops:
                    if not op.strip():
                        continue
                    qbytes = _extract_quoted_bytes(op)
                    if qbytes is not None:
                        if len(qbytes) > 2:
                            raise ValueError(f"String literal too long for .WORD: {op!r}")
                        val = qbytes[0] | (qbytes[1] << 8 if len(qbytes) == 2 else 0)
                        emit_word(val, line)
                        continue
                    if pass_num == 2:
                        try:
                            val = eval_expr(op, symbols, cur_sec().pc, radix)
                        except KeyError as exc:
                            pass_errors.append({"line": line, "flag": "U", "message": _fmt_undef_msg(exc)})
                            val = 0
                        except ValueError as exc:
                            tok = op.strip()
                            if "too long" in str(exc).lower():
                                raise
                            if len(tok) == 1 and tok.isalpha() and tok.upper() not in symbols and tok not in symbols:
                                val = tok.encode("ascii", errors="replace")[0]
                            else:
                                pass_errors.append({"line": line, "flag": "E", "message": str(exc)})
                                val = 0
                    else:
                        val = 0
                    emit_word(val, line)
            elif mnem == ".IDENT":
                errors.append({"line": line_no, "flag": "O", "message": "Directive .IDENT is excluded by 1806VM2 profile"})
            elif mnem in (".PAGE", ".SBTTL", ".TITLE"):
                continue
            elif mnem in (".LIST", ".NLIST"):
                _l_ops = [x.strip().upper() for x in ops if x.strip()]
                if _l_ops and pass_num == 2:
                    for _flg in _l_ops:
                        if _flg not in LIST_FIELDS:
                            pass_errors.append({"line": line, "flag": "E", "message": f"Unknown {mnem} field: {_flg}"})
                continue
            elif mnem == ".BYTE":
                _emit_kind[0] = "DATA"
                for op in ops:
                    if not op.strip():
                        continue
                    qbytes = _extract_quoted_bytes(op)
                    if qbytes is not None:
                        for idx, b in enumerate(qbytes):
                            emit_byte(b, line if idx == 0 else "")
                        continue
                    if pass_num == 2:
                        try:
                            val = eval_expr(op, symbols, cur_sec().pc, radix)
                        except KeyError as exc:
                            pass_errors.append({"line": line, "flag": "U", "message": _fmt_undef_msg(exc)})
                            val = 0
                        except (ValueError, KeyError):
                            tok = op.strip()
                            if len(tok) == 1 and tok.isalpha() and tok.upper() not in symbols and tok not in symbols:
                                val = tok.encode("ascii", errors="replace")[0]
                            else:
                                if len(tok) == 2 and tok.startswith("'") and tok[1].isalpha():
                                    val = ord(tok[1])
                                else:
                                    raise
                    else:
                        val = 0
                    emit_byte(val, line)
            elif mnem in (".ASCII", ".ASCIZ", ".ASCIIZ"):
                _emit_kind[0] = "DATA"
                text = rest.strip().strip('"')
                raw_bytes = text.encode("ascii", errors="replace")
                for idx, b in enumerate(raw_bytes):
                    emit_byte(b, line if idx == 0 else "")
                if mnem in (".ASCIZ", ".ASCIIZ"):
                    emit_byte(0)
                if cur_sec().pc & 1:
                    emit_byte(0)
            elif mnem == ".BLKW":
                _emit_kind[0] = "BSS"
                try:
                    cnt = eval_expr(ops[0], symbols, cur_sec().pc, radix)
                except ValueError as exc:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "E", "message": str(exc)})
                    continue
                for _ in range(max(0, cnt)):
                    emit_word(0)
            elif mnem == ".BLKB":
                _emit_kind[0] = "BSS"
                try:
                    cnt = eval_expr(ops[0], symbols, cur_sec().pc, radix)
                except (ValueError, KeyError) as exc:
                    if pass_num == 2:
                        flag = "U" if isinstance(exc, KeyError) else "E"
                        msg = _fmt_undef_msg(exc) if flag == "U" else str(exc)
                        pass_errors.append({"line": line, "flag": flag, "message": msg})
                    continue
                for _ in range(max(0, cnt)):
                    emit_byte(0)
            elif mnem in FIXED_OP:
                _emit_kind[0] = "CODE"
                emit_word(FIXED_OP[mnem], line)
            elif mnem in BRANCH_OPCODES:
                _emit_kind[0] = "CODE"
                base = BRANCH_OPCODES[mnem]
                pc_now = cur_sec().pc
                if pass_num == 2:
                    op0 = ops[0].strip()
                    if re.fullmatch(r"\d+\$", op0) and f"__L{local_gen}_{op0}" in symbols:
                        target = symbols[f"__L{local_gen}_{op0}"]
                    else:
                        try:
                            if op0 in symbols:
                                target = symbols[op0]
                            else:
                                target = eval_expr(ops[0], symbols, pc_now, radix)
                        except KeyError as exc:
                            pass_errors.append({"line": line, "flag": "U", "message": _fmt_undef_msg(exc)})
                            emit_word(base, line)
                            continue
                    offset = (target - (pc_now + 2)) // 2
                    if not (-128 <= offset <= 127):
                        pass_errors.append({"line": line, "flag": "A", "message": f"Branch out of range at {pc_now:o}: {ops[0]}"})
                        emit_word(base, line)
                        continue
                    emit_word(base | (offset & 0xFF), line)
                else:
                    emit_word(base)
            elif mnem in SINGLE_OP:
                _emit_kind[0] = "CODE"
                pc_now = cur_sec().pc
                try:
                    dst_m, ext = encode_operand(ops[0], symbols, pc_now, radix, pass_num)
                except (ValueError, KeyError) as exc:
                    if pass_num == 2:
                        flag = "U" if isinstance(exc, KeyError) else "E"
                        msg = _fmt_undef_msg(exc) if flag == "U" else str(exc)
                        pass_errors.append({"line": line, "flag": flag, "message": msg})
                    emit_word(SINGLE_OP[mnem], line)
                    continue
                emit_word(SINGLE_OP[mnem] | dst_m, line)
                for w in ext:
                    emit_word(w)
            elif mnem in DOUBLE_OP:
                _emit_kind[0] = "CODE"
                pc_now = cur_sec().pc
                if len(ops) < 2:
                    pass_errors.append({"line": line, "flag": "E", "message": f"Expected two operands in {mnem}: {rest}"})
                    emit_word(DOUBLE_OP[mnem], line)
                    continue
                try:
                    src_m, src_ext = encode_operand(ops[0], symbols, pc_now, radix, pass_num)
                    dst_m, dst_ext = encode_operand(ops[1], symbols, pc_now + 2 + 2 * len(src_ext), radix, pass_num)
                    if pass_num == 2 and (src_m in (0o67, 0o77) or dst_m in (0o67, 0o77)):
                        instr_end = pc_now + 2 + 2 * len(src_ext) + 2 * len(dst_ext)
                        if src_m in (0o67, 0o77):
                            src_m, src_ext = encode_operand(ops[0], symbols, pc_now, radix, pass_num, pc_rel_base=instr_end)
                        if dst_m in (0o67, 0o77):
                            dst_m, dst_ext = encode_operand(ops[1], symbols, pc_now + 2 + 2 * len(src_ext), radix, pass_num, pc_rel_base=instr_end)
                except (ValueError, KeyError) as exc:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": ("U" if isinstance(exc, KeyError) else "E"), "message": str(exc)})
                    emit_word(DOUBLE_OP[mnem], line)
                    continue
                emit_word(DOUBLE_OP[mnem] | (src_m << 6) | dst_m, line)
                for w in src_ext:
                    emit_word(w)
                for w in dst_ext:
                    emit_word(w)
            elif mnem in REG_SRC_OP:
                pc_now = cur_sec().pc
                try:
                    src_m, ext = encode_operand(ops[0], symbols, pc_now, radix, pass_num)
                except ValueError as exc:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "E", "message": str(exc)})
                    emit_word(0, line)
                    continue
                reg_tok = ops[1].strip().upper() if len(ops) > 1 else ""
                if reg_tok not in REG_MAP:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "E", "message": f"Invalid register in {mnem}: {ops[1] if len(ops) > 1 else ''}"})
                    emit_word(REG_SRC_OP[mnem] | src_m, line)
                    for w in ext:
                        emit_word(w)
                    continue
                reg = REG_MAP[reg_tok]
                if mnem in ("MUL", "DIV", "ASHC") and (reg % 2) != 0:
                    if pass_num == 2:
                        pass_errors.append({
                            "line": line,
                            "flag": "E",
                            "message": f"{mnem} requires even register pair, got {reg_tok}",
                        })
                    emit_word(REG_SRC_OP[mnem] | (reg << 6) | src_m, line)
                    for w in ext:
                        emit_word(w)
                    continue
                emit_word(REG_SRC_OP[mnem] | (reg << 6) | src_m, line)
                for w in ext:
                    emit_word(w)
            elif mnem == "JSR":
                pc_now = cur_sec().pc
                reg_tok = ops[0].strip().upper() if ops else ""
                if reg_tok not in REG_MAP:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "E", "message": f"Invalid register in JSR: {ops[0] if ops else ''}"})
                    emit_word(0o004000, line)
                    continue
                reg = REG_MAP[reg_tok]
                try:
                    try:
                        dst_m, ext = encode_operand(ops[1], symbols, pc_now, radix, pass_num)
                    except KeyError as exc:
                        if pass_num == 2:
                            pass_errors.append({"line": line, "flag": "U", "message": _fmt_undef_msg(exc)})
                        dst_m, ext = 0, []
                except ValueError as exc:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "E", "message": str(exc)})
                    emit_word(0o004000 | (reg << 6), line)
                    continue
                emit_word(0o004000 | (reg << 6) | dst_m, line)
                for w in ext:
                    emit_word(w)
            elif mnem == "RTS":
                reg_tok = ops[0].strip().upper() if ops else ""
                if reg_tok not in REG_MAP:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "E", "message": f"Invalid register in RTS: {ops[0] if ops else ''}"})
                    emit_word(0o000200, line)
                    continue
                emit_word(0o000200 | REG_MAP[reg_tok], line)
            elif mnem == "MARK":
                try:
                    n = eval_expr(ops[0], symbols, cur_sec().pc, radix) & 0o77
                except KeyError as exc:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "U", "message": _fmt_undef_msg(exc)})
                    emit_word(0o006400, line)
                    continue
                except ValueError as exc:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "E", "message": str(exc)})
                    emit_word(0o006400, line)
                    continue
                emit_word(0o006400 | n, line)
            elif mnem == "SOB":
                pc_now = cur_sec().pc
                reg_tok = ops[0].strip().upper()
                reg_ok = reg_tok in REG_MAP
                reg = REG_MAP.get(reg_tok, 0)
                if pass_num == 2:
                    if not reg_ok:
                        pass_errors.append({"line": line, "flag": "R", "message": f"Invalid register: {ops[0].strip()}"})
                        emit_word(0o077000, line)
                        continue
                    try:
                        target = eval_expr(ops[1], symbols, pc_now, radix)
                    except KeyError as exc:
                        pass_errors.append({"line": line, "flag": "U", "message": _fmt_undef_msg(exc)})
                        emit_word(0o077000 | (reg << 6), line)
                        continue
                    raw_disp = (pc_now + 2) - target
                    if raw_disp < 0 or (raw_disp % 2) != 0:
                        pass_errors.append({"line": line, "flag": "A", "message": f"SOB invalid backward target at {pc_now:o}: {ops[1]}"})
                        emit_word(0o077000 | (reg << 6), line)
                        continue
                    disp = raw_disp // 2
                    if not (1 <= disp <= 0o77):
                        pass_errors.append({"line": line, "flag": "A", "message": f"SOB offset out of range at {pc_now:o}: {ops[1]}"})
                        emit_word(0o077000 | (reg << 6), line)
                        continue
                    emit_word(0o077000 | (reg << 6) | disp, line)
                else:
                    emit_word(0o077000 | (reg << 6))
            elif mnem in ("ORG", ".ORG"):
                if ops:
                    sec = cur_sec()
                    try:
                        sec.pc = eval_expr(ops[0], symbols, sec.pc, radix) & 0xFFFF
                    except KeyError:
                        if pass_num == 2:
                            raise
            elif mnem in ("EMT", "TRAP"):
                base = 0o104000 if mnem == "EMT" else 0o104400
                try:
                    code = eval_expr(ops[0], symbols, cur_sec().pc, radix) & 0xFF if ops else 0
                except ValueError as exc:
                    if pass_num == 2:
                        pass_errors.append({"line": line, "flag": "E", "message": str(exc)})
                    code = 0
                emit_word(base | code, line)
            elif mnem in (".GLOBL", ".GLOBAL"):
                _g_ops = [x.strip() for x in ops if x.strip()]
                if not _g_ops and pass_num == 2:
                    pass_errors.append({"line": line, "flag": "E", "message": f"Missing symbol for {mnem}"})
                for _tok in _g_ops:
                    if not re.fullmatch(r"[A-Za-z_$.][A-Za-z0-9_$.]*", _tok):
                        if pass_num == 2:
                            pass_errors.append({"line": line, "flag": "E", "message": f"Invalid symbol for {mnem}: {_tok}"})
                        continue
                    _sym = _tok.upper()
                    globals_set.add(_sym)
                    symbols.setdefault(_sym, 0)
                    if pass_num == 2 and _sym in weaks_set:
                        pass_errors.append({"line": line, "flag": "W", "message": f"Symbol declared both .GLOBL and .WEAK: {_sym}"})
            elif mnem == ".HALT":
                emit_word(0o000000, line)
            elif mnem == ".ERROR":
                if pass_num == 2:
                    msg = " ".join(ops).strip() or ".ERROR"
                    pass_errors.append({"line": line, "flag": "E", "message": msg})
            elif mnem == ".WARN":
                if pass_num == 2:
                    msg = " ".join(ops).strip() or ".WARN"
                    pass_errors.append({"line": line, "flag": "W", "message": msg})
            else:
                if _is_allowed_cyrillic_mnemonic(mnem):
                    opcode = CYRILLIC_MNEMONIC_OPCODES.get(mnem, 0o000240)
                    emit_word(opcode, line)
                    continue
                if "=" in line and not line.lstrip().startswith("."):
                    head_call = line.split(";", 1)[0].strip()
                    call_parts = head_call.split(None, 1)
                    if len(call_parts) == 2 and call_parts[0].upper() in macros:
                        for arg_tok in call_parts[1].split(","):
                            t = arg_tok.strip()
                            if "=" in t:
                                k, v = t.split("=", 1)
                                if not k.strip() or not v.strip():
                                    if pass_num == 2:
                                        pass_errors.append({"line": line, "flag": "E", "message": f"Malformed macro keyword arg: {t}"})
                                    break
                if mnem == ".PRINT":
                    tail_p = line.split(".PRINT", 1)[1].strip() if ".PRINT" in line.upper() else ""
                    bad_p = (
                        (not tail_p)
                        or (tail_p.startswith('"') and tail_p.count('"') % 2 == 1)
                        or (tail_p.startswith("<") and ">" not in tail_p)
                    )
                    if pass_num == 2:
                        if bad_p:
                            pass_errors.append({"line": line, "flag": "E", "message": "Malformed .PRINT directive"})
                        else:
                            pass_errors.append({"line": line, "flag": "P", "message": line})
                    continue
                if pass_num == 2:
                    pass_errors.append({"line": line, "flag": "E", "message": f"Unsupported mnemonic: {mnem}"})
                continue

        if rem_delim and pass_num == 2:
            pass_errors.append({"line": "<EOF>", "flag": "E", "message": "Unterminated .REM block"})
    run_pass(1)
    run_pass(2)

    section_spans: list[tuple[int, int, str]] = []
    merged = bytearray()
    listing: list[tuple[int, bytes, str]] = []
    for name in order:
        sec = sections[name]
        if not sec.is_dsect and (not sec.is_abs or name == ".ASORG"):
            sec_base = len(merged)
            merged.extend(sec.data)
            for _l_off, _l_bytes, _l_txt in sec.listing:
                listing.append((sec_base + _l_off, _l_bytes, _l_txt))
            for _st, _en, _kd in _all_section_spans.get(id(sec), []):
                ast = sec_base + _st
                aen = sec_base + _en
                if section_spans and section_spans[-1][2] == _kd and section_spans[-1][1] == ast:
                    _ps, _, _ = section_spans[-1]
                    section_spans[-1] = (_ps, aen, _kd)
                else:
                    section_spans.append((ast, aen, _kd))

    errors: list[dict] = list(pass_errors)
    cond_depth = 0
    first_if_line = 0
    src_lines = source.splitlines()
    for idx, raw_line in enumerate(src_lines, 1):
        clean = strip_comment(raw_line).strip()
        if not clean:
            continue
        _body = clean
        while ":" in _body:
            _lbl, _rest = _body.split(":", 1)
            if _lbl.strip() and not any(ch.isspace() for ch in _lbl.strip()):
                _body = _rest.strip()
            else:
                break
        head = _body.split(None, 1)[0].upper() if _body else ""
        if head in (".IF", ".IFN", ".IFDEF", ".IFNDEF", ".IFT", ".IFF", ".IFTF"):
            if cond_depth == 0 and head != ".IFF":
                first_if_line = idx
            if head != ".IFF":
                cond_depth += 1
        elif head == ".ENDC":
            if cond_depth > 0:
                cond_depth -= 1
    if cond_depth > 0:
        errors.append({"line": first_if_line or len(src_lines), "flag": "Z", "message": "Unclosed .IF/.ENDC block"})

    known = (
        set(FIXED_OP)
        | set(BRANCH_OPCODES)
        | set(SINGLE_OP)
        | set(DOUBLE_OP)
        | set(REG_SRC_OP)
        | {"JSR", "RTS", "MARK", "SOB", "EMT", "TRAP", "ORG"}
    )
    rem_delim = ""
    for idx, raw_line in enumerate(lines, 1):
        if rem_delim:
            if rem_delim in raw_line:
                rem_delim = ""
            continue
        clean = strip_comment(raw_line).strip()
        if not clean:
            continue
        head_tok = clean.split(None, 1)[0].upper()
        if head_tok == ".REM":
            rest_rem = clean[len(head_tok):].lstrip()
            delim = rest_rem[:1]
            if delim and rest_rem.count(delim) < 2:
                rem_delim = delim
            continue
        if clean.startswith("."):
            continue
        body = clean
        while ":" in body:
            lbl, rest = body.split(":", 1)
            if lbl.strip() and not any(ch.isspace() for ch in lbl.strip()):
                body = rest.strip()
            else:
                break
        if (
            not body
            or re.match(r"^[A-Za-z_.$][A-Za-z0-9_.$]*\s*={1,2}\s*.+$", body)
            or re.match(r"^[A-Za-z_.$][A-Za-z0-9_.$]*\s+(?:\.SET|\.EQU|\.ASSIGN)\s+.+$", body, flags=re.I)
        ):
            continue
        parts = body.split(None, 1)
        mnem = parts[0].upper()
        if mnem.startswith("."):
            continue
        if mnem not in known and mnem != ".PRINT" and not _is_allowed_cyrillic_mnemonic(mnem):
            errors.append({"line": idx, "flag": "E", "message": f"Unsupported mnemonic: {mnem}"})
            continue
        if len(parts) > 1:
            src_text = listing[idx - 1][2].strip() if 0 < idx <= len(listing) else ""
            has_e_or_r_on_line = any(
                e.get("flag") in ("E", "R") and (e.get("line") == idx or (src_text and str(e.get("line", "")).strip() == src_text))
                for e in errors
            )
            existing_u_msgs = {str(e.get("message", "")).strip() for e in errors if e.get("flag") == "U"}
            if not has_e_or_r_on_line:
                for op in split_operands(parts[1]):
                    token = op.lstrip("@#").split("(", 1)[0].strip()
                    if not token or token == ".":
                        continue
                    if token.startswith("'") or token.startswith("^"):
                        continue
                    up = token.upper()
                    if up in REG_MAP or token in symbols or up in symbols or re.fullmatch(r"\d+\$", token):
                        continue
                    if token in ("-", "+", "-(", "+("):
                        continue
                    if any(ch in token for ch in "+-*/&|^~<>"):
                        continue
                    if re.fullmatch(r"0*[0-9]+\.?", token):
                        continue
                    try:
                        parse_number(token, 8)
                    except ValueError:
                        msg = f"Unknown symbol: {token}"
                        if msg not in existing_u_msgs:
                            errors.append({"line": idx, "flag": "U", "message": msg})
                            existing_u_msgs.add(msg)

    if preprocess_error and not listing:
        listing.append((0, b"", f"; ERROR: {preprocess_error}"))
        errors.append({"line": 1, "flag": "E", "message": preprocess_error})
    e_line_texts = {
        str(e.get("line", "")).strip()
        for e in errors
        if e.get("flag") == "E" and isinstance(e.get("line"), str)
    }
    e_arity_tails = {
        str(e.get("message", "")).split(":", 1)[1].strip()
        for e in errors
        if e.get("flag") == "E" and "Expected two operands in " in str(e.get("message", "")) and ":" in str(e.get("message", ""))
    }
    filtered_errors: list[dict] = []
    for e in errors:
        if e.get("flag") == "U":
            msg = str(e.get("message", ""))
            if msg.startswith("Unknown symbol: "):
                tok = msg.removeprefix("Unknown symbol: ").strip()
                if tok in ("-", "+"):
                    continue
                if tok in e_line_texts or tok in e_arity_tails:
                    continue
        filtered_errors.append(e)
    invalid_regs = {
        str(e.get("message", "")).removeprefix("Invalid register:").strip().upper()
        for e in filtered_errors
        if e.get("flag") == "R" and "Invalid register:" in str(e.get("message", ""))
    }
    if invalid_regs:
        filtered_errors = [
            e for e in filtered_errors
            if not (
                e.get("flag") == "U"
                and str(e.get("message", "")).startswith("Unknown symbol: ")
                and str(e.get("message", "")).removeprefix("Unknown symbol:").strip().upper() in invalid_regs
            )
        ]
    errors = filtered_errors

    dedup_errors: list[dict] = []
    seen_err: set[tuple[str, str, str]] = set()
    for err in errors:
        key = (str(err.get("flag", "")), str(err.get("line", "")), str(err.get("message", "")))
        if key not in seen_err:
            seen_err.add(key)
            dedup_errors.append(err)
    errors = dedup_errors

    if '_mdelete_errors' in locals() and _mdelete_errors:
        errors.extend(_mdelete_errors)
        _mdelete_errors.clear()
    if '_validate_macro_concat_lines' in globals():
        errors.extend(_validate_macro_concat_lines(source))
    post_dedup: list[dict] = []
    post_seen: set[tuple[str, str, str]] = set()
    for _err in errors:
        _norm = _normalize_diag_message(str(_err.get('message', '')))
        if _norm.startswith('Unsupported radix literal:'):
            _err = dict(_err)
            _err['flag'] = 'R'
        _item = dict(_err)
        _item['message'] = _norm
        _key = (str(_item.get('flag', '')), str(_item.get('line', '')), _norm)
        if _key not in post_seen:
            post_seen.add(_key)
            post_dedup.append(_item)
    errors = post_dedup
    strict_flags = {f.upper() for f in fail_on_flags}
    if warnings_as_errors:
        strict_flags.update({"W", "Z", "Q"})
    blocking_errors = [e for e in errors if str(e.get("flag", "")).upper() in strict_flags or str(e.get("flag", "")).upper() in {"E", "U", "A", "P", "R", "Z"}]
    result = {
        "code": bytes(merged),
        "symbols": symbols,
        "entry": start_addr if start_addr is not None else 0,
        "listing": listing,
        "section_spans": section_spans,
        "errors": errors,
        "error_count": len(blocking_errors),
        "ok": len(blocking_errors) == 0,
    }
    _src_lines_norm = [ln.strip() for ln in source.splitlines()]
    _by_lfm: dict[tuple[str, str, str], dict] = {}
    _order_lfm: list[tuple[str, str, str]] = []

    def _norm_line_key(val: object) -> str:
        if isinstance(val, int):
            if 1 <= val <= len(_src_lines_norm):
                return f"src:{_src_lines_norm[val - 1]}"
            return f"num:{val}"
        s = str(val or "").strip()
        return f"src:{s}" if s else ""

    for _e in errors:
        _flag = str(_e.get("flag", ""))
        _msg = str(_e.get("message", ""))
        _lkey = _norm_line_key(_e.get("line"))
        _k = (_lkey, _flag, _msg)
        if _k not in _by_lfm:
            _by_lfm[_k] = _e
            _order_lfm.append(_k)
        else:
            _prev = _by_lfm[_k]
            if isinstance(_prev.get("line"), int) and not isinstance(_e.get("line"), int):
                _by_lfm[_k] = _e
    errors = [_by_lfm[_k] for _k in _order_lfm]

    # Build a lookup from normalized source text to 1-based listing indices
    # so string-keyed diagnostics from pass 2 or preprocessor align with listing lines.
    _listing_line_map: dict[str, list[int]] = {}
    for _idx, (_addr, _raw, _src_line) in enumerate(listing, 1):
        _key_src = _src_line.strip()
        if _key_src:
            _listing_line_map.setdefault(_key_src, []).append(_idx)

    _listing_used_ptr: dict[str, int] = {}
    _severity_map = {"W": "warning", "P": "info"}
    _line_flags: dict[int, set[str]] = {}
    normalized_errors: list[dict] = []

    for _err in errors:
        _item = dict(_err)
        _flag = str(_item.get("flag", "E") or "E").upper()
        _raw_line = _item.get("line", 0)
        _file = str(_item.get("file") or ("<preprocess>" if _raw_line == "<preprocess>" else "<source>"))
        _col = int(_item.get("col") or 0)

        if isinstance(_raw_line, int):
            _line_no = _raw_line
        else:
            _src_key = str(_raw_line or "").strip()
            _candidates = _listing_line_map.get(_src_key)
            if _candidates:
                _ptr = _listing_used_ptr.get(_src_key, 0)
                _line_no = _candidates[_ptr if _ptr < len(_candidates) else -1]
                _listing_used_ptr[_src_key] = _ptr + 1
            else:
                _line_no = 0

        _item["file"] = _file
        _item["line_no"] = _line_no
        _item["col"] = _col
        _item["flag"] = _flag
        _item["severity"] = _severity_map.get(_flag, "error")
        normalized_errors.append(_item)

        if _line_no > 0:
            _line_flags.setdefault(_line_no, set()).add(_flag)

    # Cascade suppression: if a line already carries R or E on an operand,
    # drop secondary U diagnostics on that same line.
    cascaded_errors: list[dict] = []
    for _item in normalized_errors:
        _lno = _item["line_no"]
        if _item["flag"] == "U" and _lno > 0 and (_line_flags.get(_lno, set()) & {"R", "E"}):
            continue
        cascaded_errors.append(_item)

    errors = cascaded_errors
    result["errors"] = errors
    result["listing_text"] = format_macro11_listing(result)
    return result



# === CYRILLIC_MNEMONIC_ALLOWLIST ===
CYRILLIC_MNEMONIC_ALLOWLIST = frozenset(('\u041f\u0423\u0421\u041a', '\u0428\u0410\u0413', '\u0427\u041f\u0422', '\u0427\u0427\u041f', '\u0427\u041a\u0421\u041a', '\u0427\u041a\u0421\u041f', '\u0417\u0427\u041f', '\u0417\u041a\u0421\u041a', '\u0417\u041a\u0421\u041f'))


def _normalize_diag_message(msg: str) -> str:
    if 'RADIX_UNSUPPORTED:' in msg:
        return 'Unsupported radix literal: ' + msg.split('RADIX_UNSUPPORTED:', 1)[1].strip()
    if 'RADIX_INVALID:' in msg:
        return 'Invalid radix literal: ' + msg.split('RADIX_INVALID:', 1)[1].strip()
    s = (msg or '').strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
        s = s[1:-1].strip()
    s = re.sub(r'Unknown symbol in \.[^:]+:\s*(?:Unknown symbol:\s*)+', 'Unknown symbol: ', s)
    s = re.sub(r"(?:Unknown symbol:\s*['\"]*){2,}", 'Unknown symbol: ', s)
    s = re.sub(r"^(Unknown symbol: )['\"]+(.*?)['\"]+$", r'\1\2', s)
    return s


CYRILLIC_MNEMONIC_OPCODES = {
    "ПУСК": 0o000010,
    "ШАГ": 0o000014,
    "ЧПТ": 0o000020,
    "ЧЧП": 0o000021,
    "ЧКСК": 0o000022,
    "ЧКСП": 0o000024,
    "ЗЧП": 0o000031,
    "ЗКСК": 0o000032,
    "ЗКСП": 0o000034,
}

def _is_allowed_cyrillic_mnemonic(mnem: str) -> bool:
    return mnem.upper() in CYRILLIC_MNEMONIC_ALLOWLIST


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
    listing_rows = res.get("listing", [])
    src_to_indices: dict[str, list[int]] = {}
    for _idx, (_addr, _raw, _src_line) in enumerate(listing_rows, 1):
        _k = _src_line.strip()
        if _k:
            src_to_indices.setdefault(_k, []).append(_idx)

    listing_rows = res.get("listing", [])
    src_to_indices: dict[str, list[int]] = {}
    for _idx, (_addr, _raw, _src_line) in enumerate(listing_rows, 1):
        _k = _src_line.strip()
        if _k:
            src_to_indices.setdefault(_k, []).append(_idx)

    err_by_line: dict[int, str] = {}
    for err in res.get("errors", []):
        flag = str(err.get("flag", "E") or "E").upper()
        raw_ln = err.get("line_no", err.get("line", 0))
        target_lines: list[int] = []
        if isinstance(raw_ln, int) and raw_ln > 0:
            target_lines = [raw_ln]
        elif isinstance(raw_ln, str):
            target_lines = src_to_indices.get(raw_ln.strip(), [])
        for ln in target_lines:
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
        _ln = err.get("line_no") if isinstance(err.get("line_no"), int) and err.get("line_no") > 0 else err.get("line", 0)
        _col = err.get("col", 0)
        _loc = f"{_ln}:{_col}" if _col else f"{_ln}"
        _ln = err.get("line_no") if isinstance(err.get("line_no"), int) and err.get("line_no") > 0 else err.get("line", 0)
        _col = err.get("col", 0)
        _loc = f"{_ln}:{_col}" if _col else f"{_ln}"
        lines.append(f"  [{err.get('flag', 'E')}] line {_loc}: {err.get('message', '')}")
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

# === MACRO11_TODO_EXTENSIONS_V1 ===
import re as _re

RAD50_ALPHABET = " ABCDEFGHIJKLMNOPQRSTUVWXYZ$.0123456789"

ENABL_DEFAULTS = {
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

LIST_FIELDS = {
    "SEQ", "LOC", "BIN", "BEX", "SRC", "COM",
    "MD", "MC", "ME", "MEB", "CND", "LD", "TTM", "SYM",
}


def encode_rad50_words(text: str) -> list[int]:
    cleaned = "".join(ch for ch in text.upper() if ch in RAD50_ALPHABET)
    while len(cleaned) % 3 != 0:
        cleaned += " "
    words: list[int] = []
    for i in range(0, len(cleaned), 3):
        c1 = RAD50_ALPHABET.index(cleaned[i])
        c2 = RAD50_ALPHABET.index(cleaned[i + 1])
        c3 = RAD50_ALPHABET.index(cleaned[i + 2])
        words.append(((c1 * 40 + c2) * 40 + c3) & 0xFFFF)
    return words


def encode_packed_bytes(text: str) -> list[int]:
    raw = text.encode("ascii", errors="replace")
    if len(raw) % 2 == 1:
        raw += b"\x00"
    out: list[int] = []
    for i in range(0, len(raw), 2):
        hi = (raw[i] >> 4) & 0x0F
        lo = raw[i + 1] & 0x0F
        out.append(((hi << 4) | lo) & 0xFF)
    return out


def expand_macro_concat(body: str, bindings: dict[str, str]) -> str:
    def _repl(match: _re.Match[str]) -> str:
        name = match.group(1)
        return bindings.get(name, bindings.get(name.upper(), match.group(0)))

    text = _re.sub(r"'([A-Za-z_.$][A-Za-z0-9_.$]*)'?", _repl, body)
    for k, v in sorted(bindings.items(), key=lambda kv: -len(kv[0])):
        text = _re.sub(rf"\b{_re.escape(k)}\b", v, text)
    return text


def bind_macro_args(params: list[str], call_args: list[str]) -> dict[str, str]:
    positional_defaults: list[tuple[str, str]] = []
    defaults_map: dict[str, str] = {}
    for p in params:
        p = p.strip()
        if not p:
            continue
        if "=" in p:
            name, default = [x.strip() for x in p.split("=", 1)]
        else:
            name, default = p, ""
        positional_defaults.append((name, default))
        defaults_map[name.upper()] = default

    bound = {name: default for name, default in positional_defaults}
    pos_idx = 0
    for raw_arg in call_args:
        arg = raw_arg.strip()
        if "=" in arg and not arg.startswith("#"):
            k, v = [x.strip() for x in arg.split("=", 1)]
            ku = k.upper()
            if ku not in defaults_map:
                raise KeyError(f"Unknown keyword macro argument: {k}")
            for name, _ in positional_defaults:
                if name.upper() == ku:
                    bound[name] = v
        else:
            if pos_idx < len(positional_defaults):
                name, _ = positional_defaults[pos_idx]
                bound[name] = arg
                pos_idx += 1
    return bound


def eval_iif_condition(cond: str, arg_expr: str, symbols: dict[str, int]) -> bool:
    c = cond.strip().upper()
    sym_key = arg_expr.strip().upper()
    if sym_key in symbols:
        val = int(symbols[sym_key])
    elif _re.fullmatch(r"[+-]?(?:0[xXoObB])?[0-9A-Fa-f]+", arg_expr.strip()):
        val = int(arg_expr.strip(), 0)
    else:
        val = 0

    table = {
        "EQ": val == 0,
        "NE": val != 0,
        "GT": val > 0,
        "LT": val < 0,
        "GE": val >= 0,
        "LE": val <= 0,
        "DF": sym_key in symbols,
        "NDF": sym_key not in symbols,
    }
    if c not in table:
        raise ValueError(f"Unsupported .IIF condition: {cond}")
    return table[c]


class Macro11ExtensionState:
    def __init__(self) -> None:
        self.macros: dict[str, dict] = {}
        self.section_stack: list[dict] = []
        self.weak_symbols: set[str] = set()
        self.cross_enabled: bool = True
        self.enabl_flags: dict[str, bool] = dict(ENABL_DEFAULTS)
        self.list_flags: dict[str, bool] = {k: (k not in {"ME", "MEB", "LD"}) for k in LIST_FIELDS}
        self.list_level: int = 0
        self.diagnostics: list[dict] = []

    def delete_macros(self, names: list[str]) -> None:
        for n in names:
            self.macros.pop(n.strip().upper(), None)

    def set_enabl(self, flags: list[str], enabled: bool) -> None:
        for f in flags:
            key = f.strip().upper()
            if key not in self.enabl_flags:
                raise ValueError(f"Unknown .ENABL/.DSABL flag: {f}")
            self.enabl_flags[key] = enabled

    def apply_list_directive(self, args: list[str], is_list: bool) -> None:
        if not args:
            self.list_level += 1 if is_list else -1
            return
        for a in args:
            key = a.strip().upper()
            if key not in self.list_flags:
                raise ValueError(f"Unknown .LIST/.NLIST field: {a}")
            self.list_flags[key] = is_list


# --- section-aware disassembler (stateless) ---
_NON_CODE_KINDS = frozenset({"DATA", "RAD50", "BSS", "DSECT", "RODATA", "BYTE", "WORD", "STRING", "ASCIZ"})
_RESERVE_KINDS = frozenset({"BSS", "DSECT", "GAP"})

_VM2_FIXED_OPCODES: dict[int, str] = {
    0o000000: "HALT",
    0o000001: "WAIT",
    0o000002: "RTI",
    0o000003: "BPT",
    0o000004: "IOT",
    0o000005: "RESET",
    0o000006: "RTT",
    0o000240: "NOP",
}


def _normalize_spans(spans: list[tuple[int, int, str]] | None) -> list[tuple[int, int, str]]:
    if not spans:
        return []
    cleaned = [
        (int(st), int(en), (kind or "CODE").upper())
        for st, en, kind in spans
        if int(en) > int(st)
    ]
    cleaned.sort(key=lambda item: (item[0], item[1]))
    return cleaned


def _lookup_span_kind(offset: int, spans: list[tuple[int, int, str]]) -> str:
    if not spans:
        return "CODE"
    matched: list[str] = []
    for start, end, kind in spans:
        if start <= offset < end:
            matched.append(kind)
    if not matched:
        return "GAP"
    for kind in matched:
        if kind in _NON_CODE_KINDS:
            return kind
    return matched[-1]


def _decode_vm2_word(word: int) -> str:
    if word in _VM2_FIXED_OPCODES:
        return _VM2_FIXED_OPCODES[word]
    branch_ops = globals().get("BRANCH_OPCODES") or {}
    for mnem, base in branch_ops.items():
        if (word & ~0xFF) == (base & ~0xFF):
            disp = word & 0xFF
            if disp & 0x80:
                disp -= 0x100
            return f"{mnem} {disp:+d}"
    return f".WORD {word:06o}"


def disassemble_with_spans(
    code: bytes,
    section_spans: list[tuple[int, int, str]] | None = None,
    base_addr: int = 0,
) -> list[tuple[int, str, str]]:
    spans = _normalize_spans(section_spans)
    out: list[tuple[int, str, str]] = []
    n = len(code)
    off = 0
    while off < n:
        kind = _lookup_span_kind(off, spans)
        addr = base_addr + off
        if kind in _RESERVE_KINDS:
            step = 2 if off + 1 < n else 1
            out.append((addr, kind, f".BLKW 0 ; {kind.lower()} at +{off:#x}"))
            off += step
            continue
        if kind in _NON_CODE_KINDS:
            if off + 1 >= n:
                out.append((addr, kind, f".BYTE {code[off]:#04x}"))
                break
            word = code[off] | (code[off + 1] << 8)
            out.append((addr, kind, f".WORD {word:06o}"))
            off += 2
            continue
        if off + 1 >= n:
            out.append((addr, "DATA", f".BYTE {code[off]:#04x}"))
            break
        word = code[off] | (code[off + 1] << 8)
        out.append((addr, "CODE", _decode_vm2_word(word)))
        off += 2
    return out
