#!/usr/bin/env python3
"""Кроссплатформенный макроассемблер MACRO-11 для 1806ВМ2 / К1801ВМ2."""

from __future__ import annotations

import argparse
import dataclasses
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple


@dataclasses.dataclass
class DiagError:
    file: str
    line: int
    col: int
    flag: str
    message: str
    severity: str = "error"

    def to_dict(self) -> Dict[str, object]:
        return {
            "file": self.file,
            "line": self.line,
            "col": self.col,
            "flag": self.flag,
            "message": self.message,
            "severity": self.severity,
        }


@dataclasses.dataclass
class MacroDef:
    name: str
    params: List[Tuple[str, Optional[str]]]
    body: List[Tuple[str, int, str]]


@dataclasses.dataclass
class Section:
    name: str
    kind: str = "CSECT"
    attrs: List[str] = dataclasses.field(default_factory=list)
    base: int = 0
    pc: int = 0
    bytes_map: Dict[int, int] = dataclasses.field(default_factory=dict)


REGISTERS: Dict[str, int] = {
    "R0": 0, "R1": 1, "R2": 2, "R3": 3,
    "R4": 4, "R5": 5, "SP": 6, "R6": 6, "PC": 7, "R7": 7,
}

FIXED_OPCODES: Dict[str, int] = {
    "HALT": 0o000000, "WAIT": 0o000001, "RTI": 0o000002, "BPT": 0o000003,
    "IOT": 0o000004, "RESET": 0o000005, "RTT": 0o000006,
    "ПУСК": 0o000010, "ШАГ": 0o000014, "ЧПТ": 0o000020, "ЧЧП": 0o000021,
    "ЧКСК": 0o000022, "ЧКСП": 0o000024, "ЗЧП": 0o000031, "ЗКСК": 0o000032, "ЗКСП": 0o000034,
    "NOP": 0o000240, "CLC": 0o000241, "CLV": 0o000242, "CLZ": 0o000244, "CLN": 0o000250,
    "CCC": 0o000257, "SEC": 0o000261, "SEV": 0o000262, "SEZ": 0o000264, "SEN": 0o000270,
    "SCC": 0o000277,
}

BRANCH_OPCODES: Dict[str, int] = {
    "BR": 0o000400, "BNE": 0o001000, "BEQ": 0o001400, "BGE": 0o002000, "BLT": 0o002400,
    "BGT": 0o003000, "BLE": 0o003400, "BPL": 0o100000, "BMI": 0o100400, "BHI": 0o101000,
    "BLOS": 0o101400, "BVC": 0o102000, "BVS": 0o102400, "BCC": 0o103000, "BHIS": 0o103000,
    "BCS": 0o103400, "BLO": 0o103400,
}

SINGLE_OPCODES: Dict[str, int] = {
    "SWAB": 0o000300, "CLR": 0o005000, "CLRB": 0o105000, "COM": 0o005100, "COMB": 0o105100,
    "INC": 0o005200, "INCB": 0o105200, "DEC": 0o005300, "DECB": 0o105300, "NEG": 0o005400,
    "NEGB": 0o105400, "ADC": 0o005500, "ADCB": 0o105500, "SBC": 0o005600, "SBCB": 0o105600,
    "TST": 0o005700, "TSTB": 0o105700, "ROR": 0o006000, "RORB": 0o106000, "ROL": 0o006100,
    "ROLB": 0o106100, "ASR": 0o006200, "ASRB": 0o106200, "ASL": 0o006300, "ASLB": 0o106300,
    "SXT": 0o006700, "MTPS": 0o106400, "MFPS": 0o106700, "JMP": 0o000100,
}

DOUBLE_OPCODES: Dict[str, int] = {
    "MOV": 0o010000, "MOVB": 0o110000, "CMP": 0o020000, "CMPB": 0o120000,
    "BIT": 0o030000, "BITB": 0o130000, "BIC": 0o040000, "BICB": 0o140000,
    "BIS": 0o050000, "BISB": 0o150000, "ADD": 0o060000, "SUB": 0o160000,
}

REG_DST_OPCODES: Dict[str, int] = {
    "JSR": 0o004000, "XOR": 0o074000, "MUL": 0o070000, "DIV": 0o071000,
    "ASH": 0o072000, "ASHC": 0o073000, "SOB": 0o077000,
}


def u16(val: int) -> int:
    return val & 0xFFFF


def s16(val: int) -> int:
    v = val & 0xFFFF
    return v - 0x10000 if v >= 0x8000 else v


def rad50_encode(text: str) -> List[int]:
    table = {" ": 0, "$": 0o33, ".": 0o34, "?": 0o35}
    for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
        table[ch] = i + 1
    for i, ch in enumerate("0123456789"):
        table[ch] = i + 0o36
    cleaned = [table.get(ch.upper(), 0) for ch in text]
    while len(cleaned) % 3 != 0:
        cleaned.append(0)
    words: List[int] = []
    for i in range(0, len(cleaned), 3):
        a, b, c = cleaned[i], cleaned[i + 1], cleaned[i + 2]
        words.append(u16((a * 40 + b) * 40 + c))
    return words


class Macro11Assembler:
    MAX_MACRO_DEPTH = 32
    MAX_INCLUDE_DEPTH = 16
    MAX_IF_DEPTH = 16
    MAX_REPEAT_ITERS = 65536

    def __init__(self, base_dir: Optional[Path] = None, include_dirs: Sequence[Path] = (), radix_default: int = 8) -> None:
        self.base_dir = Path(base_dir) if base_dir else Path.cwd()
        self.include_dirs = [Path(p) for p in include_dirs]
        self.radix_default = radix_default
        self.errors: List[DiagError] = []
        self.symbols: Dict[str, int] = {}
        self.redefinable: set[str] = set()
        self.globals: set[str] = set()
        self.weaks: set[str] = set()
        self.macros: Dict[str, MacroDef] = {}
        self.sections: Dict[str, Section] = {}
        self.section_order: List[str] = []
        self.current_section = ".MAIN."
        self.section_stack: List[Tuple[str, int]] = []
        self.radix = radix_default
        self.lsb_enabled = True
        self.local_block_id = 1
        self.autogen_counter = 30000
        self.title = ""
        self.subtitle = ""
        self.entry_point: Optional[int] = None

    def reset_state(self) -> None:
        self.errors.clear()
        self.symbols.clear()
        self.redefinable.clear()
        self.globals.clear()
        self.weaks.clear()
        self.macros.clear()
        self.sections.clear()
        self.section_order.clear()
        self.section_stack.clear()
        self._section_save_stack = []
        self.radix = self.radix_default
        self.lsb_enabled = True
        self.local_block_id = 1
        self.autogen_counter = 30000
        self.title = ""
        self.subtitle = ""
        self.entry_point = None
        sec = Section(name=".MAIN.", kind="CSECT", base=0, pc=0)
        self.sections[sec.name] = sec
        self.section_order.append(sec.name)
        self.current_section = sec.name

    def add_error(self, file: str, line: int, col: int, flag: str, message: str, severity: str = "error") -> None:
        flag = flag.upper()
        if flag == "U":
            for e in self.errors:
                if e.file == file and e.line == line and e.flag in ("R", "E"):
                    return
        for e in self.errors:
            if e.file == file and e.line == line and e.flag == flag and e.message == message:
                return
        self.errors.append(DiagError(file, line, col, flag, message, severity))

    def _active_section(self) -> Section:
        return self.sections[self.current_section]

    @staticmethod
    def _strip_comment(line: str) -> str:
        in_quotes = False
        escaped = False
        for i, ch in enumerate(line):
            if escaped:
                escaped = False
                continue
            if ch == "^":
                escaped = True
                continue
            if in_quotes:
                if ch == '"':
                    in_quotes = False
            else:
                if ch == '"':
                    in_quotes = True
                elif ch == ";":
                    return line[:i]
        return line

    @staticmethod
    def _split_top_level(text: str, sep: str = ",") -> List[str]:
        parts: List[str] = []
        buf: List[str] = []
        angle = 0
        paren = 0
        escaped = False
        for ch in text:
            if escaped:
                buf.append(ch)
                escaped = False
                continue
            if ch == "^":
                buf.append(ch)
                escaped = True
                continue
            if ch == "<":
                angle += 1
            elif ch == ">" and angle > 0:
                angle -= 1
            elif ch == "(":
                paren += 1
            elif ch == ")" and paren > 0:
                paren -= 1
            if ch == sep and angle == 0 and paren == 0:
                parts.append("".join(buf).strip())
                buf.clear()
            else:
                buf.append(ch)
        parts.append("".join(buf).strip())
        return parts

    @staticmethod
    def _unclosed_paren_expr(text: str) -> tuple[str, str] | None:
        depth = 0
        escaped = False
        in_char = False
        for ch in text:
            if escaped:
                escaped = False
                continue
            if ch == "^":
                escaped = True
                continue
            if in_char:
                in_char = False
                continue
            if ch == "'":
                in_char = True
                continue
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth < 0:
                    return ("extra", text)
        if depth > 0:
            return ("unclosed", text)
        return None

    def _parse_number_token(self, tok: str, file: str, line: int) -> Optional[int]:
        if not tok or not tok.strip():
            return None
        raw_t = tok
        t = raw_t.lstrip()
        sign = -1 if t.startswith("-") else 1
        if t[0] in "+-":
            t = t[1:].lstrip()
        if len(t) >= 2 and t[0] == "'":
            return sign * ord(t[1])
        t = t.strip()
        up = t.upper()
        if up.startswith("^B"):
            base, digits = 2, up[2:]
        elif up.startswith("^O"):
            base, digits = 8, up[2:]
        elif up.startswith("^D"):
            base, digits = 10, up[2:]
        elif up.startswith("^X") or up.startswith("^H"):
            base, digits = 16, up[2:]
        elif up.startswith("^R"):
            payload = up[2:]
            m_sep = re.match(r"^(\d+)[:#]([0-9A-Z]+)$", payload)
            if m_sep:
                base = int(m_sep.group(1), 10)
                digits = m_sep.group(2)
            else:
                m = re.match(r"^(16|10|8|2)([0-9A-F]+)$", payload)
                if not m:
                    m_bad = re.match(r"^(\d+)(.*)$", payload)
                    bad_base = m_bad.group(1) if m_bad else payload
                    self.add_error(file, line, 1, "R", f"Invalid ^R radix literal '{tok}' (base '{bad_base}')")
                    return None
                base = int(m.group(1), 10)
                digits = m.group(2)
            if base not in (2, 8, 10, 16):
                self.add_error(file, line, 1, "R", f"Unsupported ^R base {base}")
                return None
        elif up.startswith("0X"):
            base, digits = 16, up[2:]
        elif up.startswith("0O"):
            base, digits = 8, up[2:]
        elif up.endswith(".") and up[:-1].isdigit():
            base, digits = 10, up[:-1]
        elif len(t) == 2 and t[0] == "'":
            return sign * ord(t[1])
        else:
            base, digits = self.radix, up
        if not digits:
            self.add_error(file, line, 1, "E", f"Invalid numeric literal '{tok}'")
            return None
        try:
            return sign * int(digits, base)
        except ValueError:
            self.add_error(file, line, 1, "E", f"Invalid digit for base {base} in literal '{tok}'")
            return None

    def eval_expr(self, expr: str, file: str, line: int, allow_undef: bool = False) -> Optional[int]:
        s = expr.strip()
        if not s:
            self.add_error(file, line, 1, "E", "Empty expression")
            return None
        if s == ".":
            return self._active_section().pc
        hex_prefix = r"[0-9A-Fa-f]+(?![A-Za-z0-9.$_:])|" if getattr(self, "radix", 8) == 16 else ""
        token_re = re.compile(
            r"\^[Cc]|\^[Rr]\d+[:#][0-9A-Za-z]+|\^[BbOoDdXxHhRr][A-Za-z0-9_]+|0[XxOo][0-9A-Fa-f]+|"
            + hex_prefix
            + r"\d+\$|\d+\.|'[ -~]|[A-Za-z.$_][A-Za-z0-9.$_]*|\d+|&&|\|\||<<|>>|[+\-*/&!^()]"
        )
        tokens: List[str] = []
        idx = 0
        n_len = len(s)
        while idx < n_len:
            if s[idx].isspace():
                idx += 1
                continue
            m = token_re.match(s, idx)
            if not m:
                idx += 1
                continue
            tok = m.group(0)
            tokens.append(tok)
            idx = m.end()
            # ? MACRO-11 ??????? ???? ' ' ????? ???? ?????? ?????? ???????? ('X');
            # ???? ????? ????? ???? ???? ????????? ' (?? ?????????? ???????? ???????),
            # ???????????? ??? ??? ??????????? ???????, ? ?? ?????? ???????.
            if tok.startswith("'") and idx < n_len and s[idx] == "'":
                after = s[idx + 1 : idx + 2]
                if not after or after.isspace() or after in "+-*/&|!^(),)":
                    idx += 1
        if not tokens:
            self.add_error(file, line, 1, "E", f"Cannot tokenize expression: '{expr}'")
            return None
        pos = 0

        def peek() -> Optional[str]:
            return tokens[pos] if pos < len(tokens) else None

        def consume() -> Optional[str]:
            nonlocal pos
            tok = tokens[pos] if pos < len(tokens) else None
            pos += 1
            return tok

        def parse_or() -> Optional[int]:
            left = parse_xor()
            if left is None:
                return None
            while peek() in ("!", "||"):
                op = consume()
                right = parse_xor()
                if right is None:
                    return None
                left = u16(left | right) if op == "!" else int(bool(left or right))
            return left

        def parse_xor() -> Optional[int]:
            left = parse_and()
            if left is None:
                return None
            while peek() == "^":
                consume()
                right = parse_and()
                if right is None:
                    return None
                left = u16(left ^ right)
            return left

        def parse_and() -> Optional[int]:
            left = parse_shift()
            if left is None:
                return None
            while peek() in ("&", "&&"):
                op = consume()
                right = parse_shift()
                if right is None:
                    return None
                left = u16(left & right) if op == "&" else int(bool(left and right))
            return left

        def parse_shift() -> Optional[int]:
            left = parse_add()
            if left is None:
                return None
            while peek() in ("<<", ">>"):
                op = consume()
                right = parse_add()
                if right is None:
                    return None
                left = u16(left << (right & 15)) if op == "<<" else u16(s16(left) >> (right & 15))
            return left

        def parse_add() -> Optional[int]:
            left = parse_mul()
            if left is None:
                return None
            while peek() in ("+", "-"):
                op = consume()
                right = parse_mul()
                if right is None:
                    return None
                left = u16(left + right) if op == "+" else u16(left - right)
            return left

        def parse_mul() -> Optional[int]:
            left = parse_unary()
            if left is None:
                return None
            while peek() in ("*", "/"):
                op = consume()
                right = parse_unary()
                if right is None:
                    return None
                if op == "*":
                    left = u16(s16(left) * s16(right))
                else:
                    if right == 0:
                        self.add_error(file, line, 1, "E", "Division by zero")
                        return None
                    left = u16(int(s16(left) / s16(right)))
            return left

        def parse_unary() -> Optional[int]:
            tok = peek()
            if tok == "-":
                consume()
                v = parse_unary()
                return u16(-s16(v)) if v is not None else None
            if tok == "+":
                consume()
                return parse_unary()
            if tok and tok.upper() == "^C":
                consume()
                v = parse_unary()
                return u16(~v) if v is not None else None
            if tok == "(":
                consume()
                val = parse_or()
                if peek() != ")":
                    self.add_error(file, line, 1, "E", f"Unclosed '(' in expression '{expr}'")
                    return None
                consume()
                return val
            if tok is None:
                self.add_error(file, line, 1, "E", f"Unexpected end of expression '{expr}'")
                return None
            consume()
            if tok == ".":
                return self._active_section().pc
            if re.fullmatch(r"\d+\$", tok):
                lbl = f"LOC_{self.local_block_id}_{tok}"
                if lbl not in self.symbols:
                    matches = [v for k, v in self.symbols.items() if k.endswith("_" + tok)]
                    if matches:
                        return u16(matches[-1])
                if lbl in self.symbols:
                    return u16(self.symbols[lbl])
                if allow_undef:
                    return 0
                self.add_error(file, line, 1, "U", f"Undefined local label '{tok}'")
                return None
            num = self._parse_number_token(tok, file, line) if (tok[0].isdigit() or tok[0] in "^'") else None
            if re.fullmatch(r"\d+\$", tok):
                lbl = f"L{self.local_block_id}_{tok}"
                if lbl in self.symbols:
                    return u16(self.symbols[lbl])
                if allow_undef:
                    return 0
                self.add_error(file, line, 1, "U", f"Undefined local label '{tok}'")
                return None
            if num is not None:
                return u16(num)
            if tok.isdigit() or (tok.endswith(".") and tok[:-1].isdigit()):
                return None
            key = tok.upper()
            if key in REGISTERS:
                return REGISTERS[key]
            if key in self.symbols:
                return u16(self.symbols[key])
            if allow_undef:
                return 0
            self.add_error(file, line, 1, "U", f"Undefined symbol '{tok}'")
            return None

        result = parse_or()
        if result is not None and pos != len(tokens):
            self.add_error(file, line, 1, "E", f"Unexpected token '{tokens[pos]}' in expression '{expr}'")
            return None
        return u16(result) if result is not None else None

    @staticmethod
    def _split_code_comment(line: str):
        in_quotes = False
        quote_char = ""
        i = 0
        while i < len(line):
            ch = line[i]
            if ch == "\\" and in_quotes:
                i += 2
                continue
            if ch in ("'", '"'):
                if not in_quotes:
                    in_quotes = True
                    quote_char = ch
                elif quote_char == ch:
                    in_quotes = False
            elif ch == ";" and not in_quotes:
                return line[:i], line[i:]
            i += 1
        return line, ""

    @staticmethod
    def _normalize_reg_name(tok: str) -> str:
        t = (tok or "").strip().upper().lstrip("%")
        aliases = {"R6": "SP", "R7": "PC"}
        return aliases.get(t, t)

    def _validate_crc_macro_args(
        self,
        cand: str,
        call_args: dict,
        file: str,
        line_no: int,
        macro_depth: int = 0,
    ) -> None:
        if macro_depth > 0:
            return
        if cand not in ("CRC_GUARD_OVERLAP", "MIX_CRC_EX", "CRC_STREAM_N"):
            return
        pass_tag = getattr(self, "pass_num", getattr(self, "_pass_num", 0))
        mode_raw = str(call_args.get("CHECK_MODE", "0")).strip()
        try:
            if mode_raw.startswith(("0x", "0X", "0o", "0O", "0b", "0B")):
                check_mode = int(mode_raw, 0)
            elif mode_raw.endswith(".") and mode_raw[:-1].isdigit():
                check_mode = int(mode_raw[:-1], 10)
            else:
                check_mode = int(mode_raw, 8)
        except ValueError:
            check_mode = 0
        if check_mode <= 0:
            return
        names = ["ACC_REG", "TMP_REG", "CNT_REG", "SCR_REG"]
        if check_mode >= 2:
            names.append("SCR_IMM")
        seen = {}
        reported = getattr(self, "_crc_overlap_reported", None)
        if reported is None:
            reported = set()
            self._crc_overlap_reported = reported
        for k in names:
            v = call_args.get(k)
            if not v:
                continue
            norm = self._normalize_reg_name(str(v))
            if norm in seen:
                pair = tuple(sorted((seen[norm], k)))
                dedup_key = (pass_tag, file, line_no, norm, pair)
                if dedup_key in reported:
                    continue
                reported.add(dedup_key)
                self.add_error(
                    file,
                    line_no,
                    1,
                    "E",
                    f"Register overlap in {cand}: {seen[norm]} and {k} both resolve to {norm}",
                )
            else:
                seen[norm] = k

    def _expand_macros_in_lines(
        self,
        raw_lines: List[Tuple[str, int, str]],
        macro_depth: int = 0,
        macro_args: Optional[Dict[str, str]] = None,
        local_map: Optional[Dict[str, str]] = None,
        active_macros: Tuple[str, ...] = (),
    ) -> List[Tuple[str, int, str]]:
        if macro_depth > self.MAX_MACRO_DEPTH:
            f, ln, _ = raw_lines[0] if raw_lines else ("<macro>", 0, "")
            self.add_error(f, ln, 1, "Q", f"Macro expansion depth exceeded ({self.MAX_MACRO_DEPTH})")
            return []
        out: List[Tuple[str, int, str]] = []
        i = 0
        while i < len(raw_lines):
            file, line_no, raw = raw_lines[i]
            upper = self._strip_comment(raw).strip().upper()
            if upper == ".MEXIT":
                break
            expanded = raw
            is_macro_header = bool(re.match(r"^\s*\.MACRO\b", self._strip_comment(raw), re.IGNORECASE))
            if not is_macro_header:
                if macro_args:
                    keys_sorted = sorted(macro_args.keys(), key=len, reverse=True)
                    alt = "|".join(re.escape(k) for k in keys_sorted)
                    arg_map = {k.upper(): v for k, v in macro_args.items()}
                    # 1) ???????????? ????? ????????: PARAM'SYM, SYM'PARAM, 'PARAM'
                    concat_re = re.compile(
                        r"(?<![A-Za-z0-9_.$])(?:" + alt + r")'(?=[A-Za-z0-9_.$])"
                        r"|(?<=[A-Za-z0-9_.$])'(?:" + alt + r")(?![A-Za-z0-9_.$])"
                        r"|'(?:" + alt + r")'",
                        flags=re.IGNORECASE,
                    )
                    # 2) ????????? ?????????????-???????? (??? ??????? BNE/BMI/ACC_REG)
                    ident_re = re.compile(
                        r"(?<![A-Za-z0-9_.$])(?:" + alt + r")(?![A-Za-z0-9_.$])",
                        flags=re.IGNORECASE,
                    )
                    def _sub_concat(m: re.Match) -> str:
                        tok = m.group(0)
                        if tok.startswith("'") and tok.endswith("'") and len(tok) > 2:
                            key = tok[1:-1].upper()
                            return arg_map.get(key, tok)
                        if "'" in tok:
                            left, right = tok.split("'", 1)
                            if left.upper() in arg_map:
                                return arg_map[left.upper()] + right
                            if right.upper() in arg_map:
                                return left + arg_map[right.upper()]
                        return tok
                    def _sub_ident(m: re.Match) -> str:
                        tok = m.group(0)
                        return arg_map.get(tok.upper(), tok)
                    code_part, comment_part = self._split_code_comment(expanded)
                    code_part = concat_re.sub(_sub_concat, code_part)
                    expanded = ident_re.sub(_sub_ident, code_part) + comment_part
                if local_map:
                    lkeys = sorted(local_map.keys(), key=len, reverse=True)
                    lalt = "|".join(re.escape(k) for k in lkeys)
                    loc_re = re.compile(rf"(?<![A-Za-z0-9_.$])(?:{lalt})(?:\$)?(?![A-Za-z0-9_.$])", flags=re.IGNORECASE)
                    loc_map = {k.upper(): v for k, v in local_map.items()}
                    def _sub_loc(m: re.Match) -> str:
                        raw = m.group(0)
                        key = raw[:-1].upper() if raw.endswith("$") else raw.upper()
                        return loc_map.get(key, raw)
                    code_part, loc_comment = self._split_code_comment(expanded)
                    expanded = loc_re.sub(_sub_loc, code_part) + loc_comment

            stripped_exp = self._strip_comment(expanded).strip()
            block_label = ""
            stmt_exp = stripped_exp
            m_lbl = re.match(
                r"^((?:\d+\$\s*:\s*|(?:[A-Za-z.$_][A-Za-z0-9.$_]*::?\s*)+))(\..+)$",
                stripped_exp,
            )
            if m_lbl and re.match(r"^\.(MACRO|REPT|IRP|IRPC)\b", m_lbl.group(2), re.IGNORECASE):
                block_label = m_lbl.group(1).strip()
                stmt_exp = m_lbl.group(2).strip()
            m_def = re.match(r"^\.MACRO\s+([A-Za-z.$_][A-Za-z0-9.$_]*)(.*)$", stmt_exp, re.IGNORECASE)
            if m_def:
                m_name = m_def.group(1).upper()
                param_str = m_def.group(2).strip()
                params: List[Tuple[str, Optional[str]]] = []
                if param_str:
                    for p in self._split_top_level(param_str, ","):
                        if not p:
                            continue
                        raw_p = p.strip()
                        is_local = raw_p.startswith("?")
                        clean_p = raw_p[1:].strip() if is_local else raw_p
                        if "=" in clean_p:
                            pn, pv = clean_p.split("=", 1)
                            key = pn.strip().upper()
                            params.append((("?" + key) if is_local else key, pv.strip()))
                        else:
                            key = clean_p.strip().upper()
                            params.append((("?" + key) if is_local else key, None))
                body: List[Tuple[str, int, str]] = []
                depth = 1
                i += 1
                while i < len(raw_lines) and depth > 0:
                    rf, rl, rline = raw_lines[i]
                    ru = self._strip_comment(rline).strip().upper()
                    ru = re.sub(r'^(?:[A-Z.$_][A-Z0-9.$_]*|\d+\$)\s*:\s*', '', ru)
                    if re.match(r"^\.MACRO\b", ru):
                        depth += 1
                    elif re.match(r"^\.ENDM\b", ru):
                        depth -= 1
                        if depth == 0:
                            break
                    body.append((rf, rl, rline))
                    i += 1
                if depth != 0:
                    self.add_error(file, line_no, 1, "E", f"Unterminated .MACRO '{m_name}'")
                self.macros[m_name] = MacroDef(m_name, params, body)
                i += 1
                continue

            m_del = re.match(r"^\.MDELETE\s+(.+)$", stripped_exp, re.IGNORECASE)
            if m_del:
                for nm in self._split_top_level(m_del.group(1), ","):
                    key = nm.strip().upper()
                    if key in self.macros:
                        del self.macros[key]
                    else:
                        self.add_error(file, line_no, 1, "M", f".MDELETE: unknown macro '{nm.strip()}'")
                i += 1
                continue

            m_rept = re.match(r"^\.REPT\s+(.+)$", stmt_exp, re.IGNORECASE)
            if m_rept:
                count_val = self.eval_expr(m_rept.group(1), file, line_no, allow_undef=True)
                count = 0 if count_val is None else s16(count_val)
                if count < 0:
                    self.add_error(file, line_no, 1, "E", f".REPT count cannot be negative: {count}")
                    count = 0
                if count > self.MAX_REPEAT_ITERS:
                    self.add_error(file, line_no, 1, "Q", f".REPT iterations exceed limit ({self.MAX_REPEAT_ITERS})")
                    count = self.MAX_REPEAT_ITERS
                body, i, ok = self._collect_block(raw_lines, i + 1, r"^\.(REPT|IRP|IRPC)\b", r"^\.ENDR\b", file, line_no, ".REPT")
                if block_label:
                    out.append((file, line_no, block_label))
                if ok:
                    for _ in range(count):
                        out.extend(self._expand_macros_in_lines(body, macro_depth + 1, macro_args, local_map))
                i += 1
                continue

            m_irp = re.match(r"^\.IRP\s+([A-Za-z.$_][A-Za-z0-9.$_]*)\s*,\s*(.+)$", stmt_exp, re.IGNORECASE)
            if m_irp:
                sym = m_irp.group(1).upper()
                items_raw = m_irp.group(2).strip()
                if items_raw.startswith("<") and items_raw.endswith(">"):
                    items_raw = items_raw[1:-1]
                items = self._split_top_level(items_raw, ",")
                body, i, ok = self._collect_block(raw_lines, i + 1, r"^\.(REPT|IRP|IRPC)\b", r"^\.ENDR\b", file, line_no, ".IRP")
                if block_label:
                    out.append((file, line_no, block_label))
                if ok:
                    for item in items[: self.MAX_REPEAT_ITERS]:
                        next_args = dict(macro_args or {})
                        next_args[sym] = item
                        out.extend(self._expand_macros_in_lines(body, macro_depth + 1, next_args, local_map))
                i += 1
                continue

            m_irpc = re.match(r"^\.IRPC\s+([A-Za-z.$_][A-Za-z0-9.$_]*)\s*,\s*(.+)$", stmt_exp, re.IGNORECASE)
            if m_irpc:
                sym = m_irpc.group(1).upper()
                chars_raw = m_irpc.group(2).strip()
                if chars_raw.startswith("<") and chars_raw.endswith(">"):
                    chars_raw = chars_raw[1:-1]
                body, i, ok = self._collect_block(raw_lines, i + 1, r"^\.(REPT|IRP|IRPC)\b", r"^\.ENDR\b", file, line_no, ".IRPC")
                if block_label:
                    out.append((file, line_no, block_label))
                if ok:
                    for ch in chars_raw[: self.MAX_REPEAT_ITERS]:
                        next_args = dict(macro_args or {})
                        next_args[sym] = ch
                        out.extend(self._expand_macros_in_lines(body, macro_depth + 1, next_args, local_map))
                i += 1
                continue

            m_call = re.match(r"^((?:\d+\$\s*:\s*|(?:[A-Za-z.$_][A-Za-z0-9.$_]*::?\s*)*))([A-Za-z.$_][A-Za-z0-9.$_]*)(?:\s+(.*))?$", stripped_exp)
            if m_call:
                label_prefix = m_call.group(1).strip()
                cand = m_call.group(2).upper()
                if cand in self.macros:
                    mdef = self.macros[cand]
                    given = self._split_top_level(m_call.group(3), ",") if (m_call.group(3) or "").strip() else []
                    if cand in active_macros:
                        chain = " -> ".join((*active_macros, cand))
                        self.add_error(file, line_no, 1, "E", f"Recursive macro cycle: {chain}")
                        i += 1
                        continue
                    call_args: Dict[str, str] = {}
                    call_locals: Dict[str, str] = {}
                    pos_idx = 0
                    for pname, pdef in mdef.params:
                        if pname.startswith("?"):
                            lbl = pname[1:]
                            self.autogen_counter += 1
                            call_locals[lbl] = f"{self.autogen_counter}$"
                            continue
                        val = given[pos_idx] if pos_idx < len(given) and given[pos_idx] != "" else (pdef or "")
                        pos_idx += 1
                        if val.startswith("<") and val.endswith(">") and len(val) >= 2:
                            val = val[1:-1]
                        call_args[pname] = val
                    if label_prefix:
                        out.append((file, line_no, label_prefix))
                    self._validate_crc_macro_args(cand, call_args, file, line_no, macro_depth)
                    out.extend(
                        self._expand_macros_in_lines(
                            mdef.body,
                            macro_depth + 1,
                            call_args,
                            call_locals,
                            (*active_macros, cand),
                        )
                    )
                    i += 1
                    continue
            out.append((file, line_no, expanded))
            i += 1
        return out

    def _collect_block(
        self, lines: List[Tuple[str, int, str]], start: int, open_pat: str, close_pat: str,
        file: str, line_no: int, name: str,
    ) -> Tuple[List[Tuple[str, int, str]], int, bool]:
        body: List[Tuple[str, int, str]] = []
        depth = 1
        i = start
        while i < len(lines) and depth > 0:
            rf, rl, rline = lines[i]
            ru = self._strip_comment(rline).strip().upper()
            if re.match(open_pat, ru):
                depth += 1
            elif re.match(close_pat, ru):
                depth -= 1
                if depth == 0:
                    return body, i, True
            body.append((rf, rl, rline))
            i += 1
        self.add_error(file, line_no, 1, "E", f"Unterminated {name} block")
        return body, len(lines) - 1, False

    def _load_file_lines(self, path: Path, depth: int, seen: set[Path]) -> List[Tuple[str, int, str]]:
        resolved = path.resolve()
        if depth > self.MAX_INCLUDE_DEPTH:
            self.add_error(str(path), 1, 1, "Q", f".INCLUDE depth exceeded ({self.MAX_INCLUDE_DEPTH})")
            return []
        if resolved in seen:
            self.add_error(str(path), 1, 1, "E", f"Circular .INCLUDE detected: '{path}'")
            return []
        if not resolved.exists():
            self.add_error(str(path), 1, 1, "O", f"File not found: '{path}'")
            return []
        seen_next = set(seen)
        seen_next.add(resolved)
        raw_lines = resolved.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        result: List[Tuple[str, int, str]] = []
        for idx, line in enumerate(raw_lines, start=1):
            stripped = self._strip_comment(line).strip()
            m_inc = re.match(r"^\.INCLUDE\s+(.+)$", stripped, re.IGNORECASE)
            if m_inc:
                spec = m_inc.group(1).strip().strip('"').strip("<>")
                inc_path = self._resolve_include(spec, resolved.parent)
                result.extend(self._load_file_lines(inc_path, depth + 1, seen_next))
            else:
                result.append((str(resolved), idx, line))
        return result

    def _resolve_include(self, spec: str, current_dir: Path) -> Path:
        p = Path(spec)
        if p.is_absolute():
            return p
        cand = current_dir / p
        if cand.exists():
            return cand
        for inc_dir in self.include_dirs:
            c2 = inc_dir / p
            if c2.exists():
                return c2
        return cand

    def _resolve_reg_num(self, name: str, pass_num: int):
        key = name.strip().upper().lstrip("%")
        if key in REGISTERS:
            return REGISTERS[key]
        sym_val = self.symbols.get(key)
        if isinstance(sym_val, int) and 0 <= sym_val <= 7:
            return sym_val
        if sym_val is None and pass_num == 1:
            return 0
        return None

    def _parse_operand(self, op: str, file: str, line: int, pass_num: int, pc_offset: int = 4) -> Tuple[int, Optional[int], bool]:
        t = op.strip()
        up = t.upper().lstrip("%")
        if up in REGISTERS:
            return REGISTERS[up], None, True
        if t.startswith("@#"):
            expr = t[2:].strip()
            if not expr:
                self.add_error(file, line, 1, "E", "Missing expression after @#")
                return 0o37, 0, False
            val = self.eval_expr(expr, file, line, allow_undef=(pass_num == 1))
            return 0o37, u16(val if val is not None else 0), False
        if t.startswith("#"):
            expr = t[1:].strip()
            if not expr:
                self.add_error(file, line, 1, "E", "Missing expression after #")
                return 0o27, 0, False
            val = self.eval_expr(expr, file, line, allow_undef=(pass_num == 1))
            return 0o27, u16(val if val is not None else 0), False
        m = re.match(r"^@?\(([A-Za-z0-9_.$]+)\)\+$", t)
        reg_num = self._resolve_reg_num(m.group(1), pass_num) if m else None
        if m and reg_num is not None:
            return (0o30 if t.startswith("@") else 0o20) | reg_num, None, False
        m = re.match(r"^@?-\(([A-Za-z0-9_.$]+)\)$", t)
        reg_num = self._resolve_reg_num(m.group(1), pass_num) if m else None
        if m and reg_num is not None:
            return (0o50 if t.startswith("@") else 0o40) | reg_num, None, False
        if t.startswith("@"):
            reg_num = self._resolve_reg_num(t[1:], pass_num)
            if reg_num is not None:
                return 0o10 | reg_num, None, False
        m = re.match(r"^(@?)\(([A-Za-z0-9_.$]+)\)$", t)
        reg_num = self._resolve_reg_num(m.group(2), pass_num) if m else None
        if m and reg_num is not None:
            if m.group(1) == "@":
                return 0o70 | reg_num, 0, False
            return 0o10 | reg_num, None, False
        if t in ("()", "@()"):
            self.add_error(file, line, 1, "E", f"Empty register in operand '{op}'")
            return 0o10, None, False
        m_bad_reg = re.match(r"^@?\([^)]*\)\+?$", t)
        if m_bad_reg:
            m_ok_reg = re.match(r"^@?\(([A-Za-z0-9_.$]+)\)\+?$", t)
            if not m_ok_reg or self._resolve_reg_num(m_ok_reg.group(1), pass_num) is None:
                self.add_error(file, line, 1, "E", f"Invalid register syntax in operand '{op}'")
                return 0o10, None, False
        m_idx_chk = re.match(r"^(@?)([^(]*)\(([^)]*)\)$", t)
        if m_idx_chk and m_idx_chk.group(2) != "":
            reg_tok = m_idx_chk.group(3).strip().upper().lstrip("%")
            if reg_tok not in REGISTERS:
                self.add_error(file, line, 1, "E", f"Invalid register '{m_idx_chk.group(3)}' in operand '{op}'")
                return 0o60, 0, False
        m = re.match(r"^(@?)([^(]+)\(([A-Za-z0-9]+)\)$", t)
        if m and m.group(3).upper() in REGISTERS:
            disp = self.eval_expr(m.group(2), file, line, allow_undef=(pass_num == 1))
            return (0o70 if m.group(1) == "@" else 0o60) | REGISTERS[m.group(3).upper()], u16(disp if disp is not None else 0), False
        target = self.eval_expr(t, file, line, allow_undef=(pass_num == 1))
        if target is None:
            return 0o67, 0, False
        pc_after = (self._active_section().pc + pc_offset) & 0xFFFF
        return 0o67, u16(s16(target - pc_after)), False

    def _emit_double_op(
        self,
        mnem: str,
        src_op: str,
        dst_op: str,
        file: str,
        line: int,
        pass_num: int,
    ) -> None:
        src_m, src_ext, _ = self._parse_operand(src_op, file, line, pass_num)
        dst_m, dst_ext, _ = self._parse_operand(dst_op, file, line, pass_num)
        self._emit_word(DOUBLE_OPCODES[mnem] | (src_m << 6) | dst_m, file, line)
        if src_ext is not None:
            self._emit_word(src_ext, file, line)
        if dst_ext is not None:
            self._emit_word(dst_ext, file, line)

    @staticmethod
    def _operand_uses_sp(mode: int, reg: int) -> bool:
        return reg == 6

    def _lower_xor_non_reg(
        self,
        src_op: str,
        dst_op: str,
        file: str,
        line: int,
        pass_num: int,
    ) -> None:
        src_m, src_ext, _ = self._parse_operand(src_op, file, line, pass_num)
        dst_m, dst_ext, _ = self._parse_operand(dst_op, file, line, pass_num)

        src_mode, src_reg = (src_m >> 3) & 0o7, src_m & 0o7
        dst_mode, dst_reg = (dst_m >> 3) & 0o7, dst_m & 0o7

        if dst_mode == 0 and dst_reg == 7:
            self.add_error(file, line, 1, "E", f"Cannot lower XOR into PC in '{src_op}, {dst_op}'", "E")
            return
        if self._operand_uses_sp(dst_mode, dst_reg):
            self.add_error(
                file,
                line,
                1,
                "E",
                f"Cannot safely lower XOR with SP-based destination '{dst_op}'",
                "E",
            )
            return
        if self._operand_uses_sp(src_mode, src_reg):
            self.add_error(
                file,
                line,
                1,
                "E",
                f"Cannot safely lower XOR with SP-based source '{src_op}'",
                "E",
            )
            return

        # ?? ???????? ????????? ???????, ??????????? ? ??????????? dst
        # ??? ? ????-?????????????? ????????? ?????????.
        forbidden = set()
        if dst_mode == 0:
            forbidden.add(dst_reg)
        if src_mode in (0o2, 0o3, 0o4, 0o5):
            forbidden.add(src_reg)

        tmp_key = next((f"R{r}" for r in range(6) if r not in forbidden), None)
        if tmp_key is None:
            self.add_error(
                file,
                line,
                1,
                "E",
                f"No free temporary register to lower XOR '{src_op}, {dst_op}'",
                "E",
            )
            return
        tmp_reg = REGISTERS[tmp_key]

        if pass_num == 2:
            self.add_error(file, line, 1, "W", f"Lowered XOR '{src_op}, {dst_op}' via {tmp_key}", "W")

        # ?????? 4-??????? ???? ????????? ??? ???????????? ???? ??????????.
        self._emit_double_op("MOV", tmp_key, "-(SP)", file, line, pass_num)
        self._emit_double_op("MOV", src_op, tmp_key, file, line, pass_num)
        self._emit_word(REG_DST_OPCODES["XOR"] | (tmp_reg << 6) | dst_m, file, line)
        if dst_ext is not None:
            self._emit_word(dst_ext, file, line)
        self._emit_double_op("MOV", "(SP)+", tmp_key, file, line, pass_num)
    def _emit_bytes(self, data: Sequence[int], file: str, line: int) -> None:
        sec = self._active_section()
        for b in data:
            bv = b & 0xFF
            if sec.pc in sec.bytes_map and sec.bytes_map[sec.pc] != bv:
                self.add_error(file, line, 1, "W", f"Overwrite byte at 0o{sec.pc:o}")
            sec.bytes_map[sec.pc] = bv
            sec.pc = (sec.pc + 1) & 0xFFFF

    def _emit_word(self, word: int, file: str, line: int) -> None:
        sec = self._active_section()
        if sec.pc & 1:
            self.add_error(file, line, 1, "E", f"Odd PC address 0o{sec.pc:o} for word emit")
        self._emit_bytes([word & 0xFF, (word >> 8) & 0xFF], file, line)

    def _run_pass(self, lines: List[Tuple[str, int, str]], pass_num: int) -> None:
        sec = self._active_section()
        sec.pc = sec.base
        self.radix = self.radix_default
        self.lsb_enabled = True
        self.local_block_id = 1
        cond_stack: List[Tuple[bool, bool]] = []

        def cond_active() -> bool:
            return all(a for a, _ in cond_stack)

        for file, line_no, raw in lines:
            no_comment = self._strip_comment(raw).strip()
            if not no_comment:
                continue
            m_prefix_lbl = re.match(r"^([A-Za-z.$_][A-Za-z0-9.$_]*|\d+\$)\s*:\s*(.*)$", no_comment)
            prefix_label = m_prefix_lbl.group(1) if m_prefix_lbl else None
            cond_work = m_prefix_lbl.group(2) if m_prefix_lbl else no_comment
            upper = cond_work.upper()
            if prefix_label and cond_active() and upper.startswith((".IF", ".IFT", ".IFF", ".IFTF", ".ENDC")):
                if re.fullmatch(r"\d+\$", prefix_label):
                    lbl_name = f"LOC_{self.local_block_id}_{prefix_label}"
                else:
                    lbl_name = prefix_label.upper()
                self.symbols[lbl_name] = self._active_section().pc
            m_if = re.match(r"^\.IF\s+([A-Za-z]+)\s*,\s*(.+)$", upper)
            if m_if:
                if len(cond_stack) >= self.MAX_IF_DEPTH:
                    self.add_error(file, line_no, 1, "Q", f".IF nesting depth exceeded ({self.MAX_IF_DEPTH})")
                    continue
                args = self._split_top_level(m_if.group(2), ",")
                if not cond_active():
                    cond_stack.append((False, True))
                    continue
                truth = self._eval_cond(m_if.group(1), args, file, line_no, pass_num)
                cond_stack.append((truth, truth))
                continue
            if upper == ".IFT":
                if not cond_stack:
                    self.add_error(file, line_no, 1, "E", ".IFT without matching .IF")
                else:
                    parent_ok = all(a for a, _ in cond_stack[:-1])
                    _, seen = cond_stack[-1]
                    cond_stack[-1] = (parent_ok and seen, seen)
                continue
            if upper == ".IFF":
                if not cond_stack:
                    self.add_error(file, line_no, 1, "E", ".IFF without matching .IF")
                else:
                    parent_ok = all(a for a, _ in cond_stack[:-1])
                    _, seen = cond_stack[-1]
                    cond_stack[-1] = (parent_ok and (not seen), seen)
                continue
            if upper == ".IFTF":
                if not cond_stack:
                    self.add_error(file, line_no, 1, "E", ".IFTF without matching .IF")
                else:
                    parent_ok = all(a for a, _ in cond_stack[:-1])
                    _, seen = cond_stack[-1]
                    cond_stack[-1] = (parent_ok, seen)
                continue
            if upper == ".ENDC":
                if not cond_stack:
                    self.add_error(file, line_no, 1, "E", ".ENDC without matching .IF")
                else:
                    cond_stack.pop()
                continue
            if not cond_active():
                continue

            work = no_comment
            while True:
                m_loc = re.match(r"^(\d+\$)\s*:(.*)$", work)
                if m_loc:
                    lbl = f"LOC_{self.local_block_id}_{m_loc.group(1)}"
                    self.symbols[lbl] = self._active_section().pc
                    work = m_loc.group(2).strip()
                    continue
                m_lbl = re.match(r"^([A-Za-z.$_][A-Za-z0-9.$_]*)(::?)(.*)$", work)
                if m_lbl:
                    name = m_lbl.group(1).upper()
                    if m_lbl.group(2) == "::":
                        self.globals.add(name)
                    if pass_num == 1:
                        if name in self.symbols and name not in self.redefinable:
                            self.add_error(file, line_no, 1, "M", f"Duplicate label '{name}'")
                        self.symbols[name] = self._active_section().pc
                    work = m_lbl.group(3).strip()
                    continue
                break
            if not work:
                continue

            m_assign = re.match(r"^([A-Za-z.$_][A-Za-z0-9.$_]*|\.)\s*(==|=)\s*(.+)$", work)
            if m_assign:
                lhs = m_assign.group(1).upper()
                op = m_assign.group(2)
                val = self.eval_expr(m_assign.group(3), file, line_no, allow_undef=(pass_num == 1))
                if val is not None:
                    if lhs == ".":
                        sec = self._active_section()
                        if val < 0 or val > 0xFFFF:
                            self.add_error(file, line_no, 1, "E", f"'.' out of 16-bit range (0o{val:o})")
                        sec.pc = val & 0xFFFF
                    else:
                        macro_temps = {"_TMP", "_CNT", "_SCR", "_POLY", "_BITS", "_ORD", "_CFG", "_PREG"}
                        if op == "==" or lhs in macro_temps:
                            self.redefinable.add(lhs)
                        elif lhs in self.symbols and lhs not in self.redefinable and self.symbols[lhs] != val and pass_num == 2:
                            self.add_error(file, line_no, 1, "M", f"Symbol '{lhs}' redefined")
                        self.symbols[lhs] = val
                continue

            parts = work.split(None, 1)
            mnem = parts[0].upper()
            operand_str = parts[1].strip() if len(parts) > 1 else ""

            if mnem == ".RADIX":
                try:
                    r_val = int(operand_str.strip(), 10)
                except ValueError:
                    r_val = None
                if r_val in (2, 8, 10, 16):
                    self.radix = r_val
                else:
                    self.add_error(file, line_no, 1, "E", f"Invalid .RADIX '{operand_str}'")
                continue
            if mnem == ".TITLE":
                self.title = operand_str
                continue
            if mnem == ".SBTTL":
                self.subtitle = operand_str
                continue
            if mnem == ".END":
                if operand_str:
                    ep = self.eval_expr(operand_str, file, line_no, allow_undef=(pass_num == 1))
                    if ep is not None:
                        self.entry_point = ep
                break
            if mnem == ".EVEN":
                if self._active_section().pc & 1:
                    self._emit_bytes([0], file, line_no)
                continue
            if mnem == ".ODD":
                if (self._active_section().pc & 1) == 0:
                    self._emit_bytes([0], file, line_no)
                continue
            if mnem == ".WORD":
                for item in self._split_top_level(operand_str, ","):
                    if re.fullmatch(r"\x27.", item.strip()):
                        v = ord(item.strip()[1])
                    else:
                        v = self.eval_expr(item, file, line_no, allow_undef=(pass_num == 1))
                    self._emit_word(v if v is not None else 0, file, line_no)
                continue
            if mnem == ".BYTE":
                for item in self._split_top_level(operand_str, ","):
                    if re.fullmatch(r"\x27.", item.strip()):
                        v = ord(item.strip()[1])
                    else:
                        v = self.eval_expr(item, file, line_no, allow_undef=(pass_num == 1))
                    self._emit_bytes([v if v is not None else 0], file, line_no)
                continue
            if mnem in (".ASCII", ".ASCIZ"):
                text = self._parse_delim_text(operand_str, file, line_no)
                if text is not None:
                    raw_b = list(text.encode("latin1", errors="replace"))
                    if mnem == ".ASCIZ":
                        raw_b.append(0)
                    self._emit_bytes(raw_b, file, line_no)
                continue
            if mnem == ".RAD50":
                text = self._parse_delim_text(operand_str, file, line_no)
                if text is not None:
                    for w in rad50_encode(text):
                        self._emit_word(w, file, line_no)
                continue
            if mnem == ".BLKB":
                n = self.eval_expr(operand_str, file, line_no, allow_undef=(pass_num == 1))
                if n is not None:
                    self._emit_bytes([0] * s16(n), file, line_no)
                continue
            if mnem == ".BLKW":
                n = self.eval_expr(operand_str, file, line_no, allow_undef=(pass_num == 1))
                if n is not None:
                    for _ in range(s16(n)):
                        self._emit_word(0, file, line_no)
                continue
            if mnem == ".ERROR":
                self.add_error(file, line_no, 1, "E", f".ERROR: {operand_str}")
                continue
            if mnem == ".PRINT":
                self.add_error(file, line_no, 1, "I", f".PRINT: {operand_str}", severity="info")
                continue

            if mnem == ".ASECT":
                if operand_str.strip():
                    self.add_error(file, line_no, 1, "E", "Unexpected operand for .ASECT")
                sec = self.sections.get(".ABS.")
                if sec is None:
                    sec = Section(name=".ABS.", kind="ASECT", base=0, pc=0)
                    self.sections[".ABS."] = sec
                    self.section_order.append(".ABS.")
                else:
                    sec.kind = "ASECT"
                self.current_section = ".ABS."
                continue
            if mnem in (".ORG", "ORG"):
                if not operand_str.strip():
                    self.add_error(file, line_no, 1, "E", "Missing operand for .ORG")
                    continue
                val = self.eval_expr(operand_str.strip(), file, line_no, allow_undef=(pass_num == 1))
                if val is not None:
                    addr = val & 0xFFFF
                    sec = self._active_section()
                    if addr < sec.pc and pass_num == 2:
                        self.add_error(file, line_no, 1, "W", f".ORG moves backwards in {sec.name} (0o{sec.pc:o} -> 0o{addr:o})")
                    if not sec.bytes_map and sec.pc == sec.base:
                        sec.base = addr
                    sec.pc = addr
                continue
            if mnem in (".CSECT", ".PSECT", ".DSECT"):
                parts_sec = [x.strip() for x in self._split_top_level(operand_str, ",") if x.strip()] if operand_str.strip() else []
                sname = parts_sec[0].upper() if parts_sec else (".MAIN." if mnem == ".CSECT" else ".UNNAMED.")
                kind = "DSECT" if mnem == ".DSECT" else ("CSECT" if mnem == ".CSECT" else "PSECT")
                attrs = {a.upper() for a in parts_sec[1:]}
                if "RO" in attrs and "RW" in attrs:
                    self.add_error(file, line_no, 1, "E", "Conflicting section attributes RO and RW")
                if "REL" in attrs and "ABS" in attrs:
                    self.add_error(file, line_no, 1, "E", "Conflicting section attributes REL and ABS")
                if "OVR" in attrs and "CON" in attrs:
                    self.add_error(file, line_no, 1, "E", "Conflicting section attributes OVR and CON")
                sec = self.sections.get(sname)
                if sec is None:
                    sec = Section(name=sname, kind=kind, base=0, pc=0)
                    self.sections[sname] = sec
                    self.section_order.append(sname)
                self.current_section = sname
                continue
            if mnem == ".SAVE":
                sec = self._active_section()
                stack = getattr(self, "_section_save_stack", None)
                if stack is None:
                    stack = []
                    self._section_save_stack = stack
                stack.append((sec.name, sec.kind, sec.base, sec.pc))
                continue
            if mnem == ".RESTORE":
                stack = getattr(self, "_section_save_stack", None)
                if not stack:
                    self.add_error(file, line_no, 1, "E", ".RESTORE with empty section stack")
                    continue
                sname, kind, base, pc = stack.pop()
                sec = self.sections.get(sname)
                if sec is None:
                    sec = Section(name=sname, kind=kind, base=base, pc=pc)
                    self.sections[sname] = sec
                    if sname not in self.section_order:
                        self.section_order.append(sname)
                else:
                    sec.kind = kind
                    sec.base = base
                    sec.pc = pc
                self.current_section = sname
                continue
            self._encode_instruction(mnem, operand_str, file, line_no, pass_num)

        if cond_stack:
            self.add_error(file, line_no, 1, "E", f"Unterminated .IF block (depth={len(cond_stack)})")

    def _eval_cond(self, cond: str, args: List[str], file: str, line: int, pass_num: int) -> bool:
        c = cond.upper()
        if c in ("IDN", "DIF"):
            if len(args) < 2:
                self.add_error(file, line, 1, "E", f".IF {c} requires 2 arguments")
                return False
            eq = args[0].strip().upper() == args[1].strip().upper()
            return eq if c == "IDN" else not eq
        def _is_blank(arg: str) -> bool:
            s = arg.strip()
            if s.startswith("<") and s.endswith(">") and len(s) >= 2:
                s = s[1:-1].strip()
            return s == ""
        if c == "B":
            return len(args) == 0 or _is_blank(args[0])
        if c == "NB":
            return len(args) > 0 and not _is_blank(args[0])
        if c in ("DF", "DEF"):
            return bool(args) and args[0].strip().upper() in self.symbols
        if c in ("NDF", "IFNDF"):
            return not args or args[0].strip().upper() not in self.symbols
        val = self.eval_expr(args[0], file, line, allow_undef=(pass_num == 1)) if args else 0
        sv = s16(val or 0)
        return {"EQ": sv == 0, "Z": sv == 0, "NE": sv != 0, "NZ": sv != 0, "GT": sv > 0, "G": sv > 0, "LT": sv < 0, "L": sv < 0, "GE": sv >= 0, "LE": sv <= 0}.get(c, False)

    def _parse_delim_text(self, spec: str, file: str, line: int) -> Optional[str]:
        s = spec.strip()
        if len(s) < 2:
            self.add_error(file, line, 1, "E", "Invalid delimited string")
            return None
        delim = s[0]
        end_idx = s.find(delim, 1)
        if end_idx == -1:
            self.add_error(file, line, 1, "E", f"Unterminated delimiter '{delim}'")
            return None
        return s[1:end_idx]

    def _encode_instruction(self, mnem: str, op_str: str, file: str, line: int, pass_num: int) -> None:
        if mnem in FIXED_OPCODES:
            self._emit_word(FIXED_OPCODES[mnem], file, line)
            return
        if mnem in BRANCH_OPCODES:
            target = self.eval_expr(op_str, file, line, allow_undef=(pass_num == 1))
            pc_next = (self._active_section().pc + 2) & 0xFFFF
            disp = 0
            if target is not None:
                diff = target - pc_next
                if diff % 2 != 0 and pass_num == 2:
                    self.add_error(file, line, 1, "E", f"Odd branch target for {mnem}")
                disp = diff // 2
                if (disp < -128 or disp > 127) and pass_num == 2:
                    self.add_error(file, line, 1, "R", f"Branch offset out of range ({disp}) for {mnem}")
            self._emit_word(BRANCH_OPCODES[mnem] | (disp & 0xFF), file, line)
            return
        if mnem == "RTS":
            reg_key = op_str.strip().upper().lstrip("%")
            if reg_key not in REGISTERS:
                self.add_error(file, line, 1, "E", f"Invalid register for RTS: '{op_str}'")
                return
            self._emit_word(0o000200 | REGISTERS[reg_key], file, line)
            return
        if mnem == "MARK":
            nn = self.eval_expr(op_str, file, line, allow_undef=(pass_num == 1))
            self._emit_word(0o006400 | ((nn or 0) & 0x3F), file, line)
            return
        if mnem in ("EMT", "TRAP"):
            base = 0o104000 if mnem == "EMT" else 0o104400
            nn = self.eval_expr(op_str, file, line, allow_undef=(pass_num == 1))
            self._emit_word(base | ((nn or 0) & 0xFF), file, line)
            return
        if mnem in SINGLE_OPCODES:
            mode, ext, _ = self._parse_operand(op_str, file, line, pass_num)
            self._emit_word(SINGLE_OPCODES[mnem] | mode, file, line)
            if ext is not None:
                self._emit_word(ext, file, line)
            return
        if mnem in DOUBLE_OPCODES:
            bad_paren = self._unclosed_paren_expr(op_str)
            if bad_paren is not None:
                kind, bad_expr = bad_paren
                msg = f"Unclosed '(' in expression '{bad_expr}'" if kind == 'unclosed' else f"Unexpected ')' in expression '{bad_expr}'"
                self.add_error(file, line, 1, 'E', msg)
                return
            ops = self._split_top_level(op_str, ",")
            if any(not o.strip() for o in ops):
                self.add_error(file, line, 1, "E", f"{mnem} has empty operand")
                return
            if len(ops) != 2:
                self.add_error(file, line, 1, "E", f"{mnem} requires 2 operands")
                return
            src_m, src_ext, _ = self._parse_operand(ops[0], file, line, pass_num, pc_offset=4)
            dst_offset = 6 if src_ext is not None else 4
            dst_m, dst_ext, _ = self._parse_operand(ops[1], file, line, pass_num, pc_offset=dst_offset)
            self._emit_word(DOUBLE_OPCODES[mnem] | (src_m << 6) | dst_m, file, line)
            if src_ext is not None:
                self._emit_word(src_ext, file, line)
            if dst_ext is not None:
                self._emit_word(dst_ext, file, line)
            return
        if mnem in REG_DST_OPCODES:
            bad_paren = self._unclosed_paren_expr(op_str)
            if bad_paren is not None:
                kind, bad_expr = bad_paren
                msg = f"Unclosed '(' in expression '{bad_expr}'" if kind == 'unclosed' else f"Unexpected ')' in expression '{bad_expr}'"
                self.add_error(file, line, 1, 'E', msg)
                return
            ops = self._split_top_level(op_str, ",")
            if any(not o.strip() for o in ops):
                self.add_error(file, line, 1, "E", f"{mnem} has empty operand")
                return
            if len(ops) != 2:
                self.add_error(file, line, 1, "E", f"{mnem} requires 2 operands")
                return
            r_key = ops[0].strip().upper().lstrip("%")
            if r_key in REGISTERS:
                reg = REGISTERS[r_key]
            elif mnem == "XOR":
                self._lower_xor_non_reg(ops[0], ops[1], file, line, pass_num)
                return
            else:
                sym_val = self.symbols.get(r_key)
                if sym_val is None and pass_num == 1:
                    reg = 0
                elif isinstance(sym_val, int) and 0 <= sym_val <= 7:
                    reg = sym_val
                else:
                    self.add_error(file, line, 1, "E", f"Invalid register '{ops[0]}' for {mnem}")
                    return
            if mnem == "SOB":
                target = self.eval_expr(ops[1], file, line, allow_undef=(pass_num == 1))
                pc_next = (self._active_section().pc + 2) & 0xFFFF
                disp = 0
                if target is not None:
                    diff = pc_next - target
                    if diff % 2 != 0 and pass_num == 2:
                        self.add_error(file, line, 1, "E", "Odd SOB target")
                    disp = diff // 2
                    if (disp < 0 or disp > 63) and pass_num == 2:
                        self.add_error(file, line, 1, "R", f"SOB offset out of range ({disp})")
                self._emit_word(REG_DST_OPCODES[mnem] | (reg << 6) | (disp & 0x3F), file, line)
                return
            dst_m, dst_ext, _ = self._parse_operand(ops[1], file, line, pass_num)
            self._emit_word(REG_DST_OPCODES[mnem] | (reg << 6) | dst_m, file, line)
            if dst_ext is not None:
                self._emit_word(dst_ext, file, line)
            return
        self.add_error(file, line, 1, "O", f"Unknown mnemonic or directive '{mnem}'")

    def assemble_files(self, files: Sequence[Path]) -> Dict[str, object]:
        self._crc_overlap_reported = set()
        self.reset_state()
        raw_lines: List[Tuple[str, int, str]] = []
        for f in files:
            raw_lines.extend(self._load_file_lines(Path(f), depth=0, seen=set()))
        expanded = self._expand_macros_in_lines(raw_lines)
        self._run_pass(expanded, pass_num=1)
        for sec in self.sections.values():
            sec.bytes_map.clear()
            sec.pc = sec.base
        pass1_errors = list(self.errors)
        self.errors.clear()
        self._run_pass(expanded, pass_num=2)
        merged = pass1_errors + self.errors
        self.errors = []
        for e in merged:
            self.add_error(e.file, e.line, e.col, e.flag, e.message, e.severity)
        blocking = [e for e in self.errors if e.flag in ("E", "U", "O", "M", "Q", "R")]
        warns = [e for e in self.errors if e.flag == "W" or e.severity == "W"]
        ok = len(blocking) == 0
        flat_bytes: Dict[int, int] = {}
        for sname in self.section_order:
            flat_bytes.update(self.sections[sname].bytes_map)
        return {
            "ok": ok,
            "error_count": len(blocking),
            "warning_count": len(warns),
            "errors": [e.to_dict() for e in blocking],
            "warnings": [e.to_dict() for e in warns],
            "symbols": dict(sorted(self.symbols.items())),
            "entry_point": self.entry_point,
            "section_spans": getattr(self, "last_section_spans", []),
            "bytes": dict(sorted(flat_bytes.items())),
        }


def format_intel_hex(bytes_map: Dict[int, int], width: int = 16) -> str:
    if not bytes_map:
        return ":00000001FF\n"
    addrs = sorted(bytes_map.keys())
    lines: List[str] = []
    i = 0
    while i < len(addrs):
        start = addrs[i]
        chunk: List[int] = []
        cur = start
        while i < len(addrs) and addrs[i] == cur and len(chunk) < width:
            chunk.append(bytes_map[cur])
            cur += 1
            i += 1
        rec = [len(chunk), (start >> 8) & 0xFF, start & 0xFF, 0x00] + chunk
        csum = (-sum(rec)) & 0xFF
        lines.append(":" + "".join(f"{b:02X}" for b in rec) + f"{csum:02X}")
    lines.append(":00000001FF")
    return "\n".join(lines) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="MACRO-11 assembler for 1806ВМ2 / К1801ВМ2")
    parser.add_argument("files", nargs="+")
    parser.add_argument("-I", "--include", action="append", default=[])
    parser.add_argument("--radix", type=int, default=8, choices=(2, 8, 10, 16))
    parser.add_argument("--format", choices=("bin", "hex", "json"), default="json")
    parser.add_argument("-o", "--output")
    parser.add_argument("--no-strict-octal", action="store_true")
    args = parser.parse_args(argv)
    try:
        asm = Macro11Assembler(base_dir=Path.cwd(), include_dirs=[Path(p) for p in args.include], radix_default=args.radix)
        res = asm.assemble_files([Path(p) for p in args.files])
    except OSError as exc:
        print(f"IO_ERROR: {exc}", file=sys.stderr)
        return 2
    ok = bool(res["ok"])
    err_cnt = int(res["error_count"])
    warn_cnt = int(res.get("warning_count", 0))
    print(f"OK={ok} ERRORS={err_cnt} WARNINGS={warn_cnt}")
    for e in res["errors"]:
        if e.get("flag") == "W" or e.get("severity") == "W":
            continue
        print(f"{e['file']}:{e['line']}:{e['col']}: [{e['flag']}] {e['message']}")
    for w in res.get("warnings", []):
        print(f"{w['file']}:{w['line']}:{w['col']}: [W] {w['message']}")
    if args.output and (ok or args.format == "json"):
        bmap: Dict[int, int] = res["bytes"]  # type: ignore[assignment]
        out_path = Path(args.output)
        if args.format == "hex":
            out_path.write_text(format_intel_hex(bmap), encoding="ascii")
        elif args.format == "bin":
            if bmap:
                min_a, max_a = min(bmap), max(bmap)
                buf = bytearray(max_a - min_a + 1)
                for a, v in bmap.items():
                    buf[a - min_a] = v
                out_path.write_bytes(bytes(buf))
            else:
                out_path.write_bytes(b"")
        else:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
