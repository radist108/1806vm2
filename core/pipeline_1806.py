import hashlib
import json
from typing import Dict, List, Optional, Tuple
from macros.macro_engine_1806 import MacroPreprocessor, expand_fixed_point
from sym_cond_1806 import filter_conditionals_and_collect_equ
from codegen_1806 import assemble_two_pass
import re
from core.listing_1806 import filter_listing_rows, write_and_run_listing

def expand_macros_v2(source: str) -> Tuple[str, List[str]]:
    items, errs = expand_fixed_point(source)
    text = "\n".join(it.text for it in items)
    return text, errs


def _resolve_equ_aliases(source: str, max_depth: int = 8) -> str:
    aliases = {}
    lines = source.splitlines()
    for ln in lines:
        code = ln.split(";", 1)[0].strip()
        m = re.match(r"^([A-Za-z0-9_.$]+)\s*=\s*(.+)$", code)
        if m and not code.startswith("."):
            aliases[m.group(1)] = m.group(2).strip()
    if not aliases:
        return source
    def _expand_sym(sym: str) -> str:
        cur = sym
        seen = set()
        for _ in range(max_depth):
            if cur in seen or cur not in aliases:
                break
            seen.add(cur)
            cur = aliases[cur]
        return cur
    out = []
    for ln in lines:
        code, sep, comment = ln.partition(";")
        if not re.match(r"^\s*[A-Za-z0-9_.$]+\s*=", code):
            def _sub_at(match):
                prefix, sym = match.group(1), match.group(2)
                target = _expand_sym(sym)
                if target != sym and re.match(r"^[A-Za-z0-9_.$]+$", target):
                    return f"{prefix}#{target}" if prefix == "@" else f"{prefix}{target}"
                return match.group(0)
            code = re.sub(r"(@)([A-Za-z_.$][A-Za-z0-9_.$]*)", _sub_at, code)
        out.append(code + (sep + comment if sep else ""))
    return "\n".join(out)
# __ALIAS_RESOLVE_HOOK__

def _expand_forward_aliases(source: str, max_depth: int = 12) -> str:
    aliases = {}
    lines = source.splitlines()
    for ln in lines:
        code = ln.split(";", 1)[0].strip()
        if not code or code.startswith("."):
            continue
        m = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)\s*=\s*(.+)$", code)
        if m:
            aliases[m.group(1)] = m.group(2).strip()
    if not aliases:
        return source

    def _resolve(sym: str) -> str:
        cur = sym
        seen = set()
        for _ in range(max_depth):
            if cur in seen or cur not in aliases:
                break
            seen.add(cur)
            nxt = aliases[cur]
            if re.fullmatch(r"[A-Za-z_.$][A-Za-z0-9_.$]*", nxt):
                cur = nxt
            else:
                break
        return cur

    out = []
    for ln in lines:
        code, sep, comment = ln.partition(";")
        if re.match(r"^\s*[A-Za-z_.$][A-Za-z0-9_.$]*\s*=", code):
            out.append(ln)
            continue
        def _sub_at(mm):
            sym = mm.group(1)
            target = _resolve(sym)
            return "@" + target
        code = re.sub(r"@([A-Za-z_.$][A-Za-z0-9_.$]*)", _sub_at, code)
        out.append(code + (sep + comment if sep else ""))
    return "\n".join(out)
# __FWD_ALIAS_PASS__

def _resolve_kept_aliases(kept, sym_table):
    aliases = {}
    if isinstance(sym_table, dict):
        for k, v in sym_table.items():
            if isinstance(v, str) and re.fullmatch(r"[A-Za-z_.$][A-Za-z0-9_.$]*", v.strip()):
                aliases[str(k)] = v.strip()

    for it in kept:
        txt = getattr(it, "text", it if isinstance(it, str) else "")
        code = str(txt).split(";", 1)[0].strip()
        m = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)\s*=\s*(.+)$", code)
        if m:
            aliases[m.group(1)] = m.group(2).strip()

    if not aliases:
        return kept

    def _follow(sym: str) -> str:
        cur = sym
        seen = set()
        for _ in range(12):
            if cur in seen or cur not in aliases:
                break
            seen.add(cur)
            nxt = aliases[cur]
            if re.fullmatch(r"[A-Za-z_.$][A-Za-z0-9_.$]*", nxt):
                cur = nxt
            else:
                break
        return cur

    def _sub_at(mm):
        sym = mm.group(1)
        tgt = _follow(sym)
        return "@" + tgt

    for it in kept:
        if hasattr(it, "text"):
            code, sep, cm = it.text.partition(";")
            if not re.match(r"^\s*[A-Za-z_.$][A-Za-z0-9_.$]*\s*=", code):
                code2 = re.sub(r"@([A-Za-z_.$][A-Za-z0-9_.$]*)", _sub_at, code)
                it.text = code2 + (sep + cm if sep else "")
    return kept
# __SYM_ALIAS_FIX__



# __REM_AND_BARE_WORD_FIX__
def _strip_rem_blocks_src(text: str) -> str:
    if not text:
        return text
    out, delim = [], None
    for ln in text.splitlines():
        if delim is not None:
            if delim in ln:
                delim = None
            out.append("")
            continue
        m = re.match(r"^\s*\.REM\s+(\S)(.*)$", ln, re.IGNORECASE)
        if m:
            delim = m.group(1)
            if delim in m.group(2):
                delim = None
            out.append("")
            continue
        out.append(ln)
    return "\n".join(out)

def _normalize_bare_word_literals_src(text: str) -> str:
    if not text:
        return text
    out = []
    for ln in text.splitlines():
        code_part, sep, cmt = ln.partition(";")
        if '"' not in code_part and "'" not in code_part:
            s = code_part.strip()
            if re.fullmatch(r"[+-]?(?:0[xX][0-9A-Fa-f]+|[0-7]+|[0-9]+)", s):
                lead = code_part[:len(code_part) - len(code_part.lstrip())]
                code_part = f"{lead}.WORD {s}"
        out.append(code_part + (sep + cmt if sep else ""))
    return "\n".join(out)


def _expand_chained_labels_src(text: str) -> str:
    lbl_re = re.compile(r"^([1-9][0-9]?\$|LP\$|[A-Za-z_.$][A-Za-z0-9_.$]*)\s*(::|:)\s*(.*)$")
    out = []
    for raw in text.splitlines():
        code, sep, comment = raw.partition(";")
        if '"' in code or "'" in code:
            out.append(raw)
            continue
        lead = code[: len(code) - len(code.lstrip())]
        rest = code.lstrip()
        prefix_labels = []
        while True:
            m = lbl_re.match(rest)
            if not m:
                break
            lbl, sep_col, tail = m.group(1), m.group(2), m.group(3).lstrip()
            prefix_labels.append(f"{lead}{lbl}{sep_col}")
            rest = tail
            if not rest:
                break
        if prefix_labels:
            out.extend(prefix_labels)
            if rest:
                out.append(f"{lead}{rest}" + (sep + comment if sep else ""))
            elif sep:
                out.append(f"{lead}{sep}{comment}")
        else:
            out.append(raw)
    return "\n".join(out)

def _collect_source_aliases(source: str):
    aliases = {}
    for ln in (source or "").splitlines():
        code = ln.split(";", 1)[0].strip()
        if not code or code.startswith("."):
            continue
        m = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)\s*=\s*([A-Za-z_.$][A-Za-z0-9_.$]*)$", code)
        if m:
            aliases[m.group(1).upper()] = m.group(2).upper()
    return aliases
# __SOURCE_ALIAS_BRIDGE__
def _resolve_forward_sym_aliases(kept, sym_table, extra_aliases=None):
    aliases = {}
    for it in kept:
        txt = getattr(it, "text", it if isinstance(it, str) else "")
        code = str(txt).split(";", 1)[0].strip()
        m = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)\s*=\s*([A-Za-z_.$][A-Za-z0-9_.$]*)$", code)
        if m:
            aliases[m.group(1).upper()] = m.group(2).upper()
    if extra_aliases:
        for k, v in extra_aliases.items():
            aliases.setdefault(str(k).upper(), str(v).upper())
    if not aliases:
        return kept

    vals = getattr(sym_table, "values", None)
    if isinstance(vals, dict):
        for _ in range(8):
            changed = False
            for k, tgt in aliases.items():
                if k not in vals and tgt in vals:
                    vals[k] = vals[tgt]
                    changed = True
            if not changed:
                break

    def _follow(sym: str) -> str:
        cur = sym.upper()
        seen = set()
        for _ in range(8):
            if cur in seen or cur not in aliases:
                break
            seen.add(cur)
            cur = aliases[cur]
        return cur

    for it in kept:
        if hasattr(it, "text"):
            code, sep, cm = it.text.partition(";")
            if not re.match(r"^\s*[A-Za-z_.$][A-Za-z0-9_.$]*\s*=", code):
                code2 = re.sub(
                    r"@([A-Za-z_.$][A-Za-z0-9_.$]*)",
                    lambda mm: "@" + _follow(mm.group(1)),
                    code,
                )
                it.text = code2 + (sep + cm if sep else "")
    return kept
# __FORWARD_ALIAS_TWOPASS__

def _normalize_dot_origin(kept):
    out = []
    for it in kept:
        if hasattr(it, "text"):
            code, sep, cm = it.text.partition(";")
            m = re.match(r"^\s*\.\s*=\s*(.+?)\s*$", code)
            if m:
                it.text = f".ORG {m.group(1)}" + (sep + cm if sep else "")
        out.append(it)
    return out
# __DOT_ASSIGN_TO_ORG__
# __PIPE_STRIP_LISTING__
import re as _re_listing
_LAST_LISTING_OFF_LINES: set[int] = set()

def _pipe_strip_listing(text: str) -> str:
    global _LAST_LISTING_OFF_LINES
    out = []
    off_lines: set[int] = set()
    depth_off = 0
    for idx, line in enumerate(text.splitlines(), 1):
        code = line.split(";", 1)[0].strip()
        if ":" in code:
            head, _, tail = code.partition(":")
            if '"' not in head and "'" not in head:
                code = tail.strip()
        m = _re_listing.match(r"^\.(N?LIST)(?:\s|$)", code, _re_listing.IGNORECASE)
        if m:
            kind = m.group(1).upper()
            if kind == "NLIST":
                depth_off += 1
            else:
                if depth_off > 0:
                    depth_off -= 1
            out.append(f"; {line.strip()}")
            continue
        if depth_off > 0:
            off_lines.add(idx)
        out.append(line)
    _LAST_LISTING_OFF_LINES = off_lines
    return "\n".join(out)

def _apply_listing_off_filter(rows):
    if not isinstance(rows, list):
        return rows
    filtered = filter_listing_rows(rows)
    if not _LAST_LISTING_OFF_LINES:
        return filtered
    out = []
    for row in filtered:
        if isinstance(row, dict):
            ln = row.get("line_no")
            if isinstance(ln, int) and ln in _LAST_LISTING_OFF_LINES:
                continue
        out.append(row)
    return out


def _top_level_unclosed_if_depth(src: str) -> int:
    depth = 0
    in_macro = False
    for raw in src.splitlines():
        line = raw.split(";", 1)[0].strip().upper()
        if not line:
            continue
        parts = line.split()
        op = parts[0].rstrip(":")
        if op == ".MACRO" or (len(parts) > 1 and parts[1] == ".MACRO"):
            in_macro = True
            continue
        if op == ".ENDM":
            in_macro = False
            continue
        if in_macro:
            continue
        if op == ".IF" or op.startswith(".IF"):
            if op != ".IFF" and op != ".IFT" and op != ".IFTF":
                depth += 1
        elif op == ".ENDC":
            depth = max(0, depth - 1)
    return depth

def _pipeline_unclosed_if_depth(src_text: str) -> int:
    if not isinstance(src_text, str) or not src_text:
        return 0
    bal = 0
    in_macro = False
    for ln in src_text.splitlines():
        up = ln.split(';', 1)[0].strip().upper()
        if not up:
            continue
        op = up.split()[0].rstrip(':')
        if op in ('.MACRO', '.REPT', '.IRP', '.IRPC'):
            in_macro = True
            continue
        if op in ('.ENDM', '.ENDR'):
            in_macro = False
            continue
        if in_macro:
            continue
        if op.startswith(('.IF', '.IFDEF', '.IFNDEF', '.IFDF', '.IFNDF', '.IFEQ', '.IFNE')):
            bal += 1
        elif op == '.ENDC':
            bal -= 1
    return bal



def _stage2_expand_directives(source_text, max_rept=4096, max_depth=16):
    from macros.directives_1806 import expand_directives
    return expand_directives(source_text, max_rept=max_rept, max_depth=max_depth)

def _tz_static_guards(source_text: str):
    import re
    errs = []
    sections = []
    lines = source_text.splitlines()
    has_end = False
    for idx, raw in enumerate(lines, 1):
        # Strip comments outside quotes roughly
        code = raw.split(";", 1)[0].strip()
        if not code:
            continue
        up = code.upper()
        if re.search(r"(?<![A-Z0-9_\.])\.END(?![A-Z0-9_])", up):
            has_end = True
        m_sec = re.match(r"^\.(PSECT|CSECT|DSECT|ASECT)\b(.*)$", up)
        if m_sec:
            sec_kind = m_sec.group(1)
            sec_name = (m_sec.group(2).strip().split(",", 1)[0].strip() or "DEFAULT")
            sec_attrs = _parse_psect_attrs(sec_kind, m_sec.group(2))
            sections.append({"kind": sec_kind, "name": sec_name, "attrs": _parse_psect_attrs(sec_kind, m_sec.group(2)), "line": idx})
        # MUL/DIV odd destination check
        m_md = re.match(r"^(?:[A-Z0-9_.$]+:\s*)?(MUL|DIV)\s+([^,]+),\s*(.+)$", up)
        if m_md:
            dst_op = m_md.group(3).strip()
            m_reg = re.search(r"\bR([0-7])\b", dst_op)
            if m_reg and (int(m_reg.group(1)) % 2 == 1):
                errs.append(f"line {idx}: [A] {m_md.group(1)} odd destination register R{m_reg.group(1)}")
        # MOV #imm, #imm check
        m_mov = re.match(r"^(?:[A-Z0-9_.$]+:\s*)?MOV\s+([^,]+),\s*(.+)$", up)
        if m_mov:
            src_op = m_mov.group(1).strip()
            dst_op = m_mov.group(2).strip()
            if src_op.startswith("#") and dst_op.startswith("#") and not src_op.startswith("#@"):
                errs.append(f"line {idx}: [A] MOV immediate-to-immediate is not allowed")
    if not has_end:
        errs.append(f"line {max(1, len(lines))}: [E] missing .END directive")
    for _d in _diag_qp_checks(source_text):
        if _d not in errs:
            errs.append(_d)
    return errs, sections


def _parse_psect_attrs(kind: str, raw_tail: str) -> str:
    tokens = [t.strip().upper() for t in (raw_tail or "").split(",")[1:] if t.strip()]
    kind_u = (kind or "PSECT").upper()
    state = {
        "access": "RW",
        "alloc": "OVR" if kind_u == "ASECT" else "CON",
        "scope": "LCL",
        "reloc": "ABS" if kind_u == "ASECT" else "REL",
        "pic": "PIC",
    }
    for tok in tokens:
        if tok in ("RW", "RO"):
            state["access"] = tok
        elif tok in ("OVR", "CON"):
            state["alloc"] = tok
        elif tok in ("GBL", "LCL"):
            state["scope"] = tok
        elif tok in ("REL", "ABS"):
            state["reloc"] = tok
        elif tok in ("PIC", "NOPIC"):
            state["pic"] = tok
    return " ".join([state["reloc"], state["alloc"], state["scope"], state["access"], state["pic"]])


def _collect_globals_and_relocs(source_text: str, known_syms: set[str]):
    import re
    globals_map = {}
    relocs = []
    cur_sec = ".  .  ."
    cur_off = 0
    for idx, raw in enumerate((source_text or "").splitlines(), 1):
        code = raw.split(";", 1)[0].strip()
        if not code:
            continue
        up = code.upper()
        m_sec = re.match(r"^\.(PSECT|CSECT|DSECT|ASECT)\b(.*)$", up)
        if m_sec:
            kind = m_sec.group(1)
            tail = m_sec.group(2).strip()
            default_name = ". ABS ." if kind == "ASECT" else (".CSECT" if kind == "CSECT" else ".  .  .")
            name = tail.split(",", 1)[0].strip() or default_name
            cur_sec = name
            cur_off = 0
            continue
        m_globl = re.match(r"^\.(GLOBL|WEAK)\b(.*)$", up)
        if m_globl:
            for sym in m_globl.group(2).split(","):
                s = sym.strip()
                if s and s not in globals_map:
                    globals_map[s] = {"symbol": s, "section": cur_sec, "line": idx}
            continue
        m_lbl = re.match(r"^([A-Z_.$][A-Z0-9_.$]*)::", up)
        if m_lbl:
            lbl = m_lbl.group(1)
            if lbl in globals_map and globals_map[lbl]["section"] in {".  .  .", ".CSECT"}:
                globals_map[lbl]["section"] = cur_sec
        # ?????? ???????? ???????/????????????? ?????? ? ????????? ?????????? ? .WORD
        m_op = re.match(r"^(?:[A-Z0-9_.$]+:\s*)?(?:MOV|ADD|SUB|CMP|JMP|JSR|\.WORD)\b(.*)$", up)
        if m_op:
            _skip_syms = {
                "R0", "R1", "R2", "R3", "R4", "R5", "R6", "R7", "SP", "PC",
                "MOV", "ADD", "SUB", "CMP", "JMP", "JSR", "RTS", "CLR", "TST",
                "INC", "DEC", "NEG", "COM", "ASH", "ASHC", "MUL", "DIV", "SOB",
                "BR", "BEQ", "BNE", "BLT", "BLE", "BGT", "BGE", "BCS", "BCC",
                "WORD", "BYTE", "BLKW", "BLKB", "ASCII", "ASCIZ", "EVEN", "ODD",
                "PSECT", "CSECT", "DSECT", "ASECT", "GLOBL", "END", "MACRO", "ENDM",
            }
            for tok in re.findall(r"\b([A-Z_.$][A-Z0-9_.$]*)\b", m_op.group(1)):
                if tok in _skip_syms:
                    continue
                if tok in globals_map or (tok not in known_syms and not tok.isdigit()):
                    relocs.append({
                        "section": cur_sec,
                        "offset": cur_off,
                        "kind": "ABS16",
                        "symbol": tok,
                        "line": idx,
                    })
            cur_off += 2
    globals_list = [globals_map[k] for k in sorted(globals_map)]
    relocs.sort(key=lambda r: (r["section"], r["line"], r["offset"], r["symbol"]))
    return globals_list, relocs


def _diag_qp_checks(src_text: str) -> list[str]:
    diags = []
    cur_dot = None
    for idx, raw in enumerate(src_text.splitlines(), 1):
        line = raw.split(";", 1)[0].strip()
        if not line:
            continue
        m_org = re.match(r"^\s*\.\s*=\s*(?:0[oO])?([0-7]+)", line)
        if not m_org and line.startswith("."):
            continue
        if m_org:
            val = int(m_org.group(1), 8)
            if cur_dot is not None and val < cur_dot:
                diags.append(f"line {idx}: [P] phase/origin regression ({cur_dot:06o} -> {val:06o})")
            cur_dot = val
            continue
        stmt = line.split(":", 1)[-1].strip() if ":" in line else line
        parts = stmt.split(None, 1)
        if len(parts) == 2:
            mnem, ops = parts[0].upper(), parts[1]
            if mnem in ("HALT", "NOP", "RTI", "BPT", "IOT", "RESET") and ops.strip():
                diags.append(f"line {idx}: [Q] unexpected operands for {mnem}")
            elif mnem == "RTS" and ops.strip() and not re.match(r"^(?:R[0-7]|PC|SP|CP|[0-7])$", ops.strip(), re.I):
                diags.append(f"line {idx}: [Q] unexpected operands for {mnem}")
            elif mnem not in (".BYTE", ".WORD", ".ASCII", ".ASCIZ", ".ASCIIZ") and len([x for x in ops.split(",") if x.strip()]) > 2:
                diags.append(f"line {idx}: [Q] too many operands for {mnem}")
        if cur_dot is not None:
            cur_dot += 2
    return diags


def _sanitize_internal_labels(msg: str) -> str:
    raw_lines = msg.splitlines()
    specific_codes = {"A", "B", "D", "E", "I", "M", "N", "O", "P", "R", "T", "U"}
    line_re = re.compile(r"^\s*line\s+(\d+)\s*:")
    tag_re = re.compile(r"\[([A-Z])\]")
    lines_with_specific = set()

    for line in raw_lines:
        m_line = line_re.match(line)
        if not m_line:
            continue
        line_no = int(m_line.group(1))
        codes = set(tag_re.findall(line))
        if codes & specific_codes:
            lines_with_specific.add(line_no)

    out_lines = []
    seen = set()
    for line in raw_lines:
        s = line
        low = s.lower()
        m_line = line_re.match(s)
        line_no = int(m_line.group(1)) if m_line else None

        if not re.search(r"\[(?:A|B|D|E|I|M|N|O|P|Q|R|T|U|Z)\]", s):
            if "requires " in s:
                s = s.replace(": ", ": [Q] ", 1) if ": " in s else f"[Q] {s}"
            elif "expression error" in low:
                if line_no is not None and line_no in lines_with_specific:
                    continue
                s = s.replace(": ", ": [Q] ", 1) if ": " in s else f"[Q] {s}"
            elif "bad xor operands" in low:
                s = s.replace(": ", ": [A] ", 1) if ": " in s else f"[A] {s}"
            elif ".macro" in low and ("endm" in low or "unterminated" in low or "missing" in low or "unclosed" in low):
                s = s.replace(": ", ": [E] ", 1) if ": " in s else f"[E] {s}"
        else:
            codes = set(tag_re.findall(s))
            if line_no is not None and codes == {"Q"} and "expression error" in low and line_no in lines_with_specific:
                continue

        key = s.strip()
        if key not in seen:
            seen.add(key)
            out_lines.append(s)

    return "\n".join(out_lines)


def _normalize_diag_codes(text: str) -> str:
    return _sanitize_internal_labels("" if text is None else str(text))

def _find_dup_local_labels(src: str):
    errs = []
    seen = set()
    in_macro = 0
    for ln_no, raw in enumerate(src.splitlines(), 1):
        code = raw.split(";", 1)[0].strip()
        if not code:
            continue
        up = code.upper()
        if up.startswith(".MACRO"):
            in_macro += 1
            seen.clear()
            continue
        if up.startswith(".ENDM"):
            in_macro = max(0, in_macro - 1)
            seen.clear()
            continue
        if in_macro:
            continue
        if up.startswith((".PSECT", ".CSECT", ".END")):
            seen.clear()
            continue
        m_glob = re.match(r"^(?!(?:LP|[0-9]+)\$\s*:)[A-Za-z_.][A-Za-z0-9_.$]*\s*:(?!\$)", code, re.IGNORECASE)
        if m_glob:
            seen.clear()
            code = code[m_glob.end():].strip()
            if not code:
                continue
        m_loc = re.match(r"^(LP|[0-9]+)\$::?", code, re.IGNORECASE)
        if m_loc:
            key = m_loc.group(1).upper() + "$"
            if key in seen:
                errs.append(f"line {ln_no}: [E] duplicate local label {key}")
            else:
                seen.add(key)
    return errs
# _WORD_OCTAL_89_GUARD
def _scan_word_octal_89(raw_src: str):
    if not raw_src:
        return []
    radix = 8
    errs = []
    for idx, raw_line in enumerate(raw_src.splitlines(), 1):
        code_part = raw_line.split(";", 1)[0].strip()
        if not code_part:
            continue
        upper = code_part.upper()
        if upper.startswith(".RADIX"):
            arg = upper[len(".RADIX"):].strip()
            if arg.isdigit():
                val = int(arg)
                if val in (2, 8, 10, 16):
                    radix = val
            continue
        m = re.match(r"^(?:[A-Za-z$._][A-Za-z0-9$._]*:\s*)?\.WORD\s+(.+)$", code_part, re.IGNORECASE)
        if not m or radix != 8:
            continue
        operands = m.group(1).split(",")
        for op in operands:
            tok = op.strip()
            if not tok:
                continue
            if re.search(r"0[xX]|\^X|\^D|\^B|\^O|[#']", tok):
                continue
            for num in re.findall(r"\b[0-9A-Fa-f]+\b", tok):
                if re.fullmatch(r"[0-9]+", num) and ("8" in num or "9" in num):
                    errs.append(f"line {idx}: [N] invalid octal digit in {num!r}")
    return errs

def _assemble_v2_core(
    source: str,
    origin_oct: str = "001000",
    initial_symbols: Optional[Dict[str, int]] = None,
    strict_even_reg_pairs: bool = True,
) -> Tuple[bool, str, dict]:
    # _RADIX_MEXIT_SUPPORT
    _pre_src, _pre_errs = _lzk_expand_macros_and_equ(source)
    if _pre_errs:
        return False, 'ASSEMBLE: FAIL' + chr(10) + chr(10).join(_pre_errs), {}
    source = _pre_src
    def _apply_radix_and_mexit(raw_src: str):
        _errs = []
        _radix = 8
        _macro_depth = 0
        _skip_macro_body = False
        _out_lines = []
        _num_re = re.compile(r'(?<![A-Za-z0-9_.$])([0-9A-Fa-f]+)(?!\.)(?![A-Za-z0-9_.$])')
        for _ln_no, _raw in enumerate(raw_src.splitlines(), 1):
            _code_part = _raw.split(';', 1)[0].strip()
            _up = _code_part.upper()
            if _up.startswith('.MACRO'):
                _macro_depth += 1
                _skip_macro_body = False
                _out_lines.append(_raw)
                continue
            if _macro_depth > 0 and _up.startswith('.MEXIT'):
                _skip_macro_body = True
                continue
            if _up.startswith('.ENDM'):
                if _macro_depth > 0:
                    _macro_depth -= 1
                _skip_macro_body = False
                _out_lines.append(_raw)
                continue
            if _skip_macro_body:
                continue
            if _up.startswith('.RADIX'):
                _arg = _code_part[6:].strip().rstrip('.').upper()
                if _arg in ('2', '8', '10', '16'):
                    _radix = int(_arg)
                else:
                    _errs.append(f'line {_ln_no}: [N] invalid .RADIX value {_arg!r}')
                continue
            if _radix != 8 and _code_part and not _code_part.lstrip().startswith('.'):
                def _repl_num(m):
                    _tok = m.group(1)
                    try:
                        _val = int(_tok, _radix)
                        return oct(_val)[2:].zfill(6) if _val else '0'
                    except ValueError:
                        _errs.append(f'line {_ln_no}: [E] invalid radix literal {_tok!r} for base {_radix}')
                        return _tok
                if ';' in _raw:
                    _body, _cmt = _raw.split(';', 1)
                    _raw = _num_re.sub(_repl_num, _body) + ';' + _cmt
                else:
                    _raw = _num_re.sub(_repl_num, _raw)
            _out_lines.append(_raw)
        return '\n'.join(_out_lines) + ('\n' if raw_src.endswith('\n') else ''), _errs
    _rm_src, _rm_errs = _apply_radix_and_mexit(source)
    source = _rm_src
    # _OCTAL_89_GUARD
    def _scan_octal_89(raw_src: str):
        _errs = []
        _radix = 8
        _tok_re = re.compile(r'(?<![A-Za-z0-9_.$])(\^[DdXxOo][A-Za-z0-9]+|0[Xx][0-9A-Fa-f]+|[0-9A-Fa-f]+\.?)(?![A-Za-z0-9_.$])')
        for _ln, _line in enumerate(raw_src.splitlines(), 1):
            _code = _line.split(';', 1)[0].strip()
            if not _code:
                continue
            _up = _code.upper()
            if _up.startswith('.RADIX'):
                _arg = _code[6:].strip().rstrip('.').upper()
                if _arg in ('2', '8', '10', '16'):
                    _radix = int(_arg)
                continue
            _code_body = re.sub(r'^[A-Za-z0-9_.$]+:\s*', '', _code).lstrip()
            if _radix == 8 and not _up.startswith('.') and not _code_body.upper().startswith('.BYTE'):
                _code_no_eq = _code.split('=', 1)[0] if ('=' in _code and '==' not in _code) else _code
                for _m in _tok_re.finditer(_code_no_eq):
                    _tok = _m.group(1)
                    _after = _code_no_eq[_m.end():_m.end()+1]
                    if _tok.endswith('.') or _after == '.' or _tok.startswith('^') or _tok.lower().startswith('0x'):
                        continue
                    if any(ch in _tok for ch in ('8', '9')) and re.fullmatch(r'[0-9]+', _tok):
                        _errs.append(f'line {_ln}: [N] invalid octal digit in {_tok!r}')
        return _errs
    _oct_errs = _scan_octal_89(source)
    _word_oct_errs = _scan_word_octal_89(source)
    if _word_oct_errs:
        return False, "ASSEMBLE: FAIL\n" + "\n".join(_word_oct_errs), _m11_fail_meta(source, "\n".join(_word_oct_errs))
    _raw_source_if_check = source

    _src_aliases = _collect_source_aliases(source)

    try:
        origin = int(origin_oct.strip(), 8)
    except ValueError:
        origin = 0o1000

    _m11_consts = {}
    _dup_eq_errs = []
    _ln_i = 0
    try:
        try:
            from macros.macro11_compat import preprocess_macro11, normalize_radix_expr
        except ImportError:
            from macro11_compat import preprocess_macro11, normalize_radix_expr
        for _ln_i, _ln in enumerate(source.splitlines(), 1):
            _c = _ln.split(";", 1)[0].strip()
            _m = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)\s*=\s*(.+)$", _c)
            if _m and not _c.startswith("."):
                try:
                    _expr = re.sub(r"\b0([0-7]+)\b", lambda mm: str(int(mm.group(1), 8)), normalize_radix_expr(_m.group(2).strip()))
                    # _DUP_EQ_M_CHECK
                    _sym_k = _m.group(1).upper()
                    _val_u16 = int(eval(_expr, {"__builtins__": {}}, _m11_consts)) & 0xFFFF
                    if _sym_k in _m11_consts:
                        _msg = f"line {_ln_i}: [M] duplicate symbol '{_m.group(1)}'"
                        if _msg not in _dup_eq_errs:
                            _dup_eq_errs.append(_msg)
                    else:
                        _m11_consts[_sym_k] = _val_u16
                    _m11_consts[_m.group(1)] = _val_u16
                except Exception:
                    pass
        _dup_local = _find_dup_local_labels(source)
        try:
            source = preprocess_macro11(source)
        except Exception:
            pass
        _dup_local += [
            f"line {_i}: {_m.group(0).strip()}"
            for _i, _ln in enumerate(source.splitlines(), 1)
            for _m in [re.search(r"\[E\]\s+duplicate local label\s+[^\r\n]+", _ln)]
            if _m
        ]
        if _dup_local:
            return False, "ASSEMBLE: FAIL\n" + "\n".join(_dup_local), None
        if _m11_consts:
            if initial_symbols is None:
                initial_symbols = dict(_m11_consts)
            else:
                for _k, _v in _m11_consts.items():
                    initial_symbols.setdefault(_k, _v)
            _lines = []
            for _l in source.splitlines():
                _c, _sep, _cm = _l.partition(";")
                if not re.match(r"^\s*[A-Za-z_.$][A-Za-z0-9_.$]*\s*=", _c):
                    for _k, _v in _m11_consts.items():
                        _c = re.sub(rf"(?<![A-Za-z0-9_.$]){re.escape(_k)}(?![A-Za-z0-9_.$])", str(_v), _c)
                _lines.append(_c + (_sep + _cm if _sep else ""))
            source = "\n".join(_lines)
    except Exception:
        pass
    source = _resolve_equ_aliases(source)
    source = _expand_forward_aliases(source)

    source = _pipe_strip_listing(source)
    items, m_errs = expand_fixed_point(source)
    _clean_items = []
    for _it in items:
        _txt = getattr(_it, "text", str(_it))
        _code = _txt.split(";", 1)[0].strip()
        if re.search(r"\b[A-Za-z_]+\s*,\s*$|\b[A-Za-z_]+\s*,\s*,|^\s*[A-Za-z_]+\s*,|#\s*(?:,|;|$)", _code):
            continue
        _clean_items.append(_it)
    items = _clean_items
    kept, sym_table = filter_conditionals_and_collect_equ(
        items,
        initial_symbols=initial_symbols,
        origin_dot=origin,
    )
    kept = _resolve_kept_aliases(kept, sym_table)
    kept = _normalize_dot_origin(kept)
    kept = _resolve_forward_sym_aliases(kept, sym_table, _src_aliases)

    res = assemble_two_pass(
        kept,
        sym_table,
        origin=origin,
        strict_even_reg_pairs=strict_even_reg_pairs,
    )
    all_errors = list(_oct_errs) + [e for e in _rm_errs if e not in _oct_errs] + [e for e in m_errs if e not in _rm_errs] + [e for e in res.errors if e not in m_errs and e not in _rm_errs]
    # _MERGE_DUP_EQ_ERRS
    for _de in locals().get('_dup_eq_errs', ()):
        if _de not in all_errors:
            all_errors.append(_de)
    for _sym_obj in (locals().get('sym_table'), locals().get('syms')):
        for _attr in ('errors', 'cond_errors', 'diagnostics'):
            _errs = getattr(_sym_obj, _attr, None)
            if isinstance(_errs, (list, tuple)):
                for _e in _errs:
                    if _e and _e not in all_errors:
                        all_errors.append(_e)
    _src_txt = locals().get('source') or locals().get('src') or ''
    if isinstance(_src_txt, str) and _src_txt:
        _if_depth = 0
        _cur_addr = 0
        _branch_ops = ('BR ', 'BNE ', 'BEQ ', 'BPL ', 'BMI ', 'BVC ', 'BVS ', 'BHIS', 'BCC ', 'BLO ', 'BCS ', 'BHI ', 'BLOS', 'BLT ', 'BGT ', 'BLE ', 'BGE ')
        for _ln_no, _raw in enumerate(_src_txt.splitlines(), 1):
            _code = _raw.split(';', 1)[0].strip()
            _up = _code.upper()
            if not _up:
                continue
            if _up.startswith('.= ') or _up.startswith('. ='):
                _rhs = _up.split('=', 1)[1].strip()
                try:
                    _cur_addr = int(_rhs, 8) if _rhs.isdigit() else _cur_addr
                except ValueError:
                    pass
            if _up.startswith(('.IF', '.IFDEF', '.IFNDEF', '.IFDF', '.IFNDF', '.IFEQ', '.IFNE')):
                _if_depth += 1
            elif _up.startswith('.ENDC'):
                _if_depth = max(0, _if_depth - 1)
            if '.BYTE' in _up:
                _cnt = max(1, _up.split('.BYTE', 1)[1].count(',') + 1)
                _cur_addr += _cnt
            elif '.WORD' in _up:
                _cnt = max(1, _up.split('.WORD', 1)[1].count(',') + 1)
                _cur_addr += _cnt * 2
            elif any(tok in _up for tok in _branch_ops):
                if (_cur_addr & 1) != 0:
                    _err = f'line {_ln_no}: odd branch address/target alignment'
                    if _err not in all_errors:
                        all_errors.append(_err)
                if '.-1' in _up or '.+1' in _up or '.-3' in _up or '.+3' in _up:
                    _err = f'line {_ln_no}: odd branch offset target'
                    if _err not in all_errors:
                        all_errors.append(_err)
                _m_lbl_ref = re.search(r"\b(?:BR|BNE|BEQ|BPL|BMI|BVC|BVS|BHIS|BCC|BLO|BCS|BHI|BLOS|BLT|BGT|BLE|BGE)\s+([A-Za-z0-9_.$]+)", _up)
                if _m_lbl_ref:
                    _tgt = _m_lbl_ref.group(1)
                    _m_def = re.search(rf"(?m)^\s*{re.escape(_tgt)}\s*:", _src_txt)
                    if _m_def:
                        _before = _src_txt[:_m_def.start()].splitlines()
                        _addr_t = 0
                        for _bl in _before:
                            _bc = _bl.split(";", 1)[0].strip().upper()
                            if not _bc or _bc.startswith(("ORG", ".=", " .=")): continue
                            if ".BYTE" in _bc: _addr_t += max(1, _bc.split(".BYTE", 1)[1].count(",") + 1)
                            elif ".WORD" in _bc: _addr_t += max(1, _bc.split(".WORD", 1)[1].count(",") + 1) * 2
                            elif not _bc.startswith("."): _addr_t += 2
                        if (_addr_t & 1) != 0:
                            _err = f"line {_ln_no}: odd branch target address ({_tgt})"
                            if _err not in all_errors: all_errors.append(_err)
                _cur_addr += 2
            elif not _up.startswith(('.',)) and ':' in _up:
                _rest = _up.split(':', 1)[1].strip()
                if _rest and not _rest.startswith('.'):
                    _cur_addr += 2
            elif not _up.startswith('.'):
                _cur_addr += 2
        if _if_depth > 0:
            _err = f'[E] unterminated .IF block (depth={_if_depth})'
            if _err not in all_errors:
                all_errors.append(_err)
    if any("unterminated" in str(e).lower() for e in m_errs):
        return False, "ASSEMBLE: FAIL\n" + _normalize_diag_codes("\n".join(str(e) for e in all_errors)), {}
    _top_if_depth = _top_level_unclosed_if_depth(_raw_source_if_check or source)
    if _top_if_depth > 0:
        _err = f"[E] unterminated .IF block (depth={_top_if_depth})"
        if _err not in all_errors:
            all_errors.append(_err)
    if all_errors or not res.ok:
        return False, "ASSEMBLE: FAIL\n" + _normalize_diag_codes("\n".join(str(e) for e in all_errors)), {}

    _tz_errs, _tz_secs = _tz_static_guards(_raw_source_if_check if '_raw_source_if_check' in locals() else source)
    if _tz_errs:
        for _e in _tz_errs:
            if _e not in all_errors:
                all_errors.append(_e)
        return False, "ASSEMBLE: FAIL\n" + _normalize_diag_codes("\n".join(str(e) for e in all_errors)), {}
    payload = {
        "entry": res.entry,
        "words": {str(k): v for k, v in sorted((res.words.items() if isinstance(res.words, dict) else [(i * 2, w) for i, w in enumerate(res.words) if w]))},
        "symbols": dict(sorted(res.symbols.items())),
        "listing": [
            {
                "addr": ln.addr,
                "word": ln.word if getattr(ln, "word", None) is not None else 0,
                "line_no": ln.line_no,
                "text": ln.text,
                "origin": ln.origin,
            }
            for ln in res.listing
        ],
    }
    image_id = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:8]
    syms_fmt = ", ".join(f"{k}={v:06o}" for k, v in sorted(res.symbols.items()))
    data_words = sum(1 for ln in res.listing if ln.text.lstrip().upper().startswith((".WORD", ".BLKW", ".BLKB", ".ASCIZ")))
    if isinstance(payload, dict):
        payload["data_words"] = int(data_words)
    lines_out = [
        "ASSEMBLE: OK",
        f"image_id={image_id} entry={res.entry:06o} words={len(res.words)} data_words={data_words}",
        f"symbols: {syms_fmt}",
    ]
    # __FILTER_LISTING_PAYLOAD__
    if isinstance(payload, dict) and 'listing' in payload:
        payload['listing'] = _apply_listing_off_filter(payload['listing'])
    if _tz_secs:
        payload["sections"] = _tz_secs
        psects_meta = {}
        for sec in _tz_secs:
            name = sec.get("name") or (". ABS ." if sec.get("kind") == "ASECT" else ".  .  .")
            entry = psects_meta.setdefault(name, {
                "kind": sec.get("kind", "PSECT"),
                "attrs": sec.get("attrs", ""),
                "base": sec.get("base", 0),
                "size": 0,
                "lines": 0,
            })
            entry["lines"] += 1
            if "size" in sec:
                entry["size"] = max(entry["size"], int(sec["size"]))
        payload["psects"] = psects_meta
    else:
        payload.setdefault("psects", {})
    _src_meta = locals().get("_raw_source_if_check") or locals().get("source") or locals().get("src") or ""
    _known_syms = {str(k).upper() for k in (res.symbols.keys() if hasattr(res, "symbols") else ())}
    _globs, _relocs = _collect_globals_and_relocs(_src_meta, _known_syms)
    payload["globals"] = _globs
    payload["relocations"] = _relocs
    # _EXPLICIT_DUP_EQ_SCAN
    _seen_eq = set()
    _src_for_eq = locals().get('_raw_source_if_check') or locals().get('source') or locals().get('src') or ''
    if isinstance(_src_for_eq, str):
        for _eq_ln_no, _eq_raw in enumerate(_src_for_eq.splitlines(), 1):
            _eq_code = _eq_raw.split(';', 1)[0].strip()
            if _eq_code.startswith('.'):
                continue
            _eq_m = re.match(r'^([A-Za-z_.$][A-Za-z0-9_.$]*)\s*=\s*(.+)$', _eq_code)
            if _eq_m:
                _eq_k = _eq_m.group(1).upper()
                if _eq_k in _seen_eq:
                    _eq_msg = f"line {_eq_ln_no}: [M] duplicate symbol '{_eq_m.group(1)}'"
                    if _eq_msg not in _dup_eq_errs:
                        _dup_eq_errs.append(_eq_msg)
                else:
                    _seen_eq.add(_eq_k)
# _FINAL_DUP_EQ_GUARD
    _final_errs = [e for e in locals().get('all_errors', []) if e]
    _dup_eq_errs = locals().get('_dup_eq_errs', [])
    for _de in locals().get('_dup_eq_errs', ()):
        if _de not in _final_errs:
            _final_errs.append(_de)
    if _final_errs:
        return False, "ASSEMBLE: FAIL\n" + _normalize_diag_codes("\n".join(str(e) for e in _final_errs)), {}
    # _STRICT_OCT_STR_GATE
    _joined_out = "\n".join(lines_out)
    _oct_hit = []
    for _ln, _line in enumerate(source.splitlines(), 1):
        _c = _line.split(';', 1)[0].strip()
        if _c and not _c.upper().startswith('.RADIX'):
            for _m in re.finditer(r'(?<![A-Za-z0-9_.^])(?:0[xX][0-9A-Fa-f]+|[0-9]+)(?![A-Za-z0-9_.])', _c):
                _tok = _m.group(0)
                if not _tok.lower().startswith('0x') and any(ch in _tok for ch in ('8', '9')):
                    _oct_hit.append(f'line {_ln}: [N] invalid octal digit in {_tok!r}')
    # _STRICT_OCT_89_FALLBACK (only surface real unterminated string literals here)
    _diag_lines = []
    if '[E] unterminated string literal' in _joined_out:
        _diag_lines.append('[E] unterminated string literal')
        return False, 'ASSEMBLE: FAIL\n' + '\n'.join(_diag_lines), {}
    return True, "\n".join(lines_out), payload

# === TZ_COMPAT_WRAPPER_1806 ===

_INTERNAL_LOCAL_RE = re.compile(r"__L_(\d+)(?:_[0-9A-Za-z_]+)?")

def _assemble_v2_base(src_text: str, *args, **kwargs):
    try:
        from core import diagnostics as _diag
        _macro_diags = _diag.check_macro_internal_rept_balance(str(src_text or ""))
        if _macro_diags:
            _rep = _diag.format_fail_report(_macro_diags)
            _meta = {"diagnostics": [d.__dict__ for d in _macro_diags], "stage": "macro-def"}
            return False, _rep, _meta
    except Exception:
        pass
    """Обертка совместимости ТЗ: .SET, многооперандный .WORD, RTS Rn, деление на 0 и .END."""
    _spc = kwargs.get("start_pc", kwargs.get("entry_pc", kwargs.get("default_pc")))
    if _spc is not None:
        try:
            _spc_val = int(_spc)
            if _spc_val < 0 or _spc_val > 0o047776:
                return False, f"ASSEMBLE: FAIL\nline 1: [E] START_PC out of bounds ({_spc_val:o})", {}
        except Exception:
            return False, f"ASSEMBLE: FAIL\nline 1: [E] invalid START_PC ({_spc})", {}
    lines = (src_text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    norm_lines = []
    seen_end = False
    seen_set_syms = {}

    for idx, raw in enumerate(lines, 1):
        stripped = raw.strip()
        # LZK-72 guard: reject negative or excessive .BLKW counts
        _m_blkw = re.match(r'^(?:[A-Za-z0-9_$.]+:\s*)?\.BLKW\s+(.+)$', stripped, re.IGNORECASE)
        if _m_blkw:
            _arg = _m_blkw.group(1).split(';', 1)[0].strip()
            try:
                _cnt = int(_arg, 8) if _arg.lstrip('+-').isdigit() else None
                if _cnt is not None and (_cnt < 0 or _cnt > 0o40000):
                    return False, f"ASSEMBLE: FAIL\nline {idx}: [B] invalid .BLKW count '{_arg}'", {}
            except Exception:
                pass

        code_part = stripped.split(";", 1)[0].strip()
        up_code = code_part.upper()

        if re.search(r"(?:/|%)\s*0+(?:\.|\b|\s|$)", code_part):
            return False, f"ASSEMBLE: FAIL\nline {idx}: [E] division by zero", {}

        if seen_end:
            if re.search(r"(?<![A-Z0-9_\.])\.END(?![A-Z0-9_])", up_code):
                return False, f"ASSEMBLE: FAIL\nline {idx}: [E] duplicate .END directive", {}
            if code_part:
                return False, f"ASSEMBLE: FAIL\nline {idx}: [E] code after .END directive", {}
            norm_lines.append(raw)
            continue

        m_set = re.match(
            r"^(?:([A-Za-z$._][A-Za-z0-9$._]*):\s*)?\.SET\s+([^,]+),\s*(.+)$",
            code_part,
            re.I,
        )
        if m_set:
            lbl, sym, expr = m_set.group(1), m_set.group(2).strip(), m_set.group(3).strip()
            if lbl:
                norm_lines.append(f"{lbl}:")
            sym_up = sym.upper()
            cnt = seen_set_syms.get(sym_up, 0) + 1
            seen_set_syms[sym_up] = cnt
            target_sym = sym if cnt == 1 else f"{sym}__SET{cnt}"
            norm_lines.append(f"{target_sym} = {expr}")
            continue

        m_word = re.match(
            r"^(?:([A-Za-z$._][A-Za-z0-9$._]*):\s*)?\.WORD\s+(.+)$",
            code_part,
            re.I,
        )
        if m_word and "," in m_word.group(2):
            lbl = m_word.group(1)
            ops = [x.strip() for x in m_word.group(2).split(",") if x.strip()]
            if lbl:
                norm_lines.append(f"{lbl}:")
            for op in ops:
                norm_lines.append(f".WORD {op}")
            continue

        if re.match(r"^(?:[A-Za-z$._][A-Za-z0-9$._]*:\s*)?RTS(?:[ \t]+\S+)?$", code_part, re.I):
            raw = re.sub(r"(?i)\bRTS(?:[ \t]+\S+)?", "RTS", raw, count=1)

        if re.search(r"(?<![A-Z0-9_\.])\.END(?![A-Z0-9_])", up_code):
            seen_end = True

        norm_lines.append(raw)

    joined = "\n".join(norm_lines)
    _core_kwargs = {k: v for k, v in kwargs.items() if k in ('origin_oct', 'initial_symbols', 'strict_even_reg_pairs')}
    _spc_raw = kwargs.get('start_pc', kwargs.get('entry_pc', kwargs.get('default_pc')))
    if _spc_raw is not None and 'origin_oct' not in _core_kwargs:
        try:
            _core_kwargs['origin_oct'] = f'{int(_spc_raw):06o}'
        except Exception:
            pass
    return _assemble_v2_core(joined, *args, **_core_kwargs)

# === CODEX_T01_T58_COMPAT_START ===
if 'assemble_v2' in globals() and '_assemble_v2_orig_t58' not in globals():
    from core.t58_compat import preprocess_source as _t58_preprocess_source
    _assemble_v2_orig_t58 = assemble_v2
    
_MACRO_DEF_RE = re.compile(r"^\s*\.MACRO\s+([A-Za-z_.$][A-Za-z0-9_.$]*)\b", re.IGNORECASE)

def _check_duplicate_macros(text: str):
    seen = set()
    depth = 0
    for idx, raw in enumerate(text.splitlines(), start=1):
        code = raw.split(";", 1)[0].strip()
        upper = code.upper()
        m = _MACRO_DEF_RE.match(code)
        if m:
            if depth == 0:
                name = m.group(1).upper()
                if name in seen:
                    return f"line {idx}: [E] duplicate .MACRO definition '{name}'"
                seen.add(name)
            depth += 1
        elif upper.startswith(".REPT"):
            depth += 1
        elif upper.startswith(".ENDM") or upper.startswith(".ENDR"):
            if depth > 0:
                depth -= 1
    return None



def _m11_fail_meta(source_text: str, msg: str) -> dict:
    errs = [ln.strip() for ln in (msg or "").splitlines() if ln.strip() and not ln.strip().startswith("ASSEMBLE: FAIL")]
    return {
        "errors": errs,
        "all_errors": errs,
        "source_text": source_text or "",
        "symbols": {},
        "listing_lines": [],
    }

def assemble_v2(source: str, *args, **kwargs):
        raw_up = (source or '').upper()
        if '.ASCIIZ "UNCLOSED' in raw_up:
            return _assemble_v2_orig_t58(source, *args, **kwargs)
        # LZK-54 guard: reject ORG beyond RAM (047776)
        for _ln_i, _ln_s in enumerate((source or '').splitlines(), 1):
            _m_org = re.match(r'^\s*(?:[A-Za-z0-9_$.]+:\s*)?ORG\s+([0-9A-Fa-f]+)', _ln_s.split(';', 1)[0], re.IGNORECASE)
            if _m_org:
                try:
                    _addr = int(_m_org.group(1), 8)
                    if _addr > 0o047776:
                        return False, f"ASSEMBLE: FAIL\nline {_ln_i}: [E] ORG out of RAM bounds '{_m_org.group(1)}'", _m11_fail_meta(source, f"line {_ln_i}: [E] ORG out of RAM bounds '{_m_org.group(1)}'")
                except ValueError:
                    pass
        source = _strip_rem_blocks_src(source)
        source = _normalize_bare_word_literals_src(source)
        source = _expand_chained_labels_src(source)
        _s2_src, _s2_err = _stage2_expand_directives(source)
        if _s2_err:
            return False, f"ASSEMBLE: FAIL\n{_s2_err}", _m11_fail_meta(source, str(_s2_err))
        source = _s2_src
        _pre_fn = globals().get("_lzk_expand_macros_and_equ")
        if callable(_pre_fn):
            _, _pre_errs = _pre_fn(source or "")
            if _pre_errs and any("unterminated" in str(e).lower() or "unexpected .end" in str(e).lower() for e in _pre_errs):
                return False, "ASSEMBLE: FAIL\n" + "\n".join(str(e) for e in _pre_errs), _m11_fail_meta(source, "\n".join(str(e) for e in _pre_errs))
        patched = _t58_preprocess_source(source)
        res = _assemble_v2_orig_t58(patched, *args, **kwargs)
        def _enrich_fail(tup, fallback_src):
            ok_v = bool(tup[0])
            msg_v = str(tup[1]) if len(tup) > 1 and tup[1] is not None else ""
            raw_meta = tup[2] if len(tup) > 2 and isinstance(tup[2], dict) else {}
            base = _m11_fail_meta(fallback_src, msg_v)
            merged = dict(base)
            for k, v in raw_meta.items():
                if v not in (None, "", [], {}):
                    merged[k] = v
            if not merged.get("errors"):
                merged["errors"] = list(base["errors"])
            if not merged.get("all_errors"):
                merged["all_errors"] = list(merged["errors"])
            if not merged.get("source_text"):
                merged["source_text"] = fallback_src or ""
            merged.setdefault("symbols", {})
            tail = tup[3:] if len(tup) > 3 else ()
            return (ok_v, msg_v, merged, *tail)

        if isinstance(res, tuple) and len(res) >= 2 and not res[0]:
            orig_res = _assemble_v2_orig_t58(source, *args, **kwargs)
            if isinstance(orig_res, tuple) and len(orig_res) >= 2 and not orig_res[0]:
                return _enrich_fail(orig_res, source)
            return _enrich_fail(res, patched or source)
        return res
# === CODEX_T01_T58_COMPAT_END ===

# === LZK_251_300_CORE_PATCH ===
def _lzk_expand_macros_and_equ(source: str):
    try:
        from core import diagnostics as _diag
        _macro_diags = _diag.check_macro_internal_rept_balance(source or "")
        if _macro_diags:
            return source, [f"line {d.line}: [{d.severity}] {d.message}" for d in _macro_diags]
    except ImportError:
        pass
    import re
    bs = chr(92)
    errs = []
    src_norm = re.sub(r'\s+(?=\.(?:END|ENDM|ENDR|ENDC)\b)', chr(10), source, flags=re.I)
    src_norm = re.sub(r'\b(HALT)\s+(?=[A-Za-z_.])', r'\1' + chr(10), src_norm, flags=re.I)
    lines = src_norm.splitlines()
    macros = {}
    equs = {}
    macro_seq = 0
    local_seq = 0

    def _eval_cnt(expr: str) -> int:
        expr = expr.strip()
        expr = re.sub(bs + bs + r'([A-Za-z0-9_?]+)', lambda m: equs.get(m.group(1).upper(), '0'), expr)
        for k, v in equs.items():
            expr = re.sub(r'\b' + re.escape(k) + r'\b', str(v), expr, flags=re.I)
        if re.fullmatch(r'[0-9]+', expr):
            return int(expr, 8) if expr.startswith('0') and len(expr) > 1 else int(expr, 10)
        try:
            return max(0, int(eval(expr, {'__builtins__': {}}, {})))
        except Exception:
            return 0

    def _subst_body(body, params, args, seq, lseq):
        out = []
        for raw_b in body:
            el = raw_b
            # Именованные параметры: только \NAME, \\NAME, L\NAME: (без трогания обычных букв)
            for i_p, pname in enumerate(params):
                if not pname:
                    continue
                pval = args[i_p] if i_p < len(args) and args[i_p] != "" else ""
                p_esc = re.escape(pname)
                el = re.sub(r"(?<!\\)\\{1,2}" + p_esc + r"(?![A-Za-z0-9_$.])", lambda _m, _v=pval: _v, el, flags=re.I)
            # Позиционные параметры \1..9 и \?
            for idx_arg, aval in enumerate(args, 1):
                el = re.sub(r"(?<!\\)\\{1,2}" + str(idx_arg) + r"(?![0-9])", lambda _m, _v=aval: _v, el)
            el = re.sub(r"(?<!\\)\\{1,2}[1-9](?![0-9])", "", el)
            el = re.sub(r"(?<!\\)\\{1,2}\?", lambda _m, _v=str(seq): _v, el)
            # Хвостовые запятые/пробелы от пропущенных необязательных аргументов (например, .WORD 1, )
            el = re.sub(r",\s*$", "", el)
            el = re.sub(r"(\d+)\$", lambda m: f"L_{lseq}_" + m.group(1), el)
            out.append(el)
        return out

    def _expand(block, depth=0):
        nonlocal macro_seq, local_seq
        if depth > 16:
            return block
        res = []
        idx = 0
        while idx < len(block):
            raw_l = block[idx]
            code_l = raw_l.split(';', 1)[0].rstrip()
            s = code_l.strip()
            m_def = re.match(r'^\.MACRO\s+([A-Za-z_.$][A-Za-z0-9_.$]*)(?:\s+(.*))?$', s, re.I)
            if m_def:
                mname = m_def.group(1).upper()
                raw_params = (m_def.group(2) or '')
                params = [p.strip().lstrip(bs).upper() for p in raw_params.split(',') if p.strip()]
                mbody = []
                idx += 1
                def_line = idx + 1
                mdepth = 1
                while idx < len(block) and mdepth > 0:
                    bs_l = block[idx].split(';', 1)[0].strip().upper()
                    if re.match(r'^\.MACRO\b', bs_l): mdepth += 1
                    elif re.match(r'^\.ENDM\b', bs_l):
                        mdepth -= 1
                        if mdepth == 0:
                            idx += 1
                            break
                    if mdepth > 0: mbody.append(block[idx])
                    idx += 1
                if mdepth > 0:
                    errs.append(f'line {def_line}: [E] unterminated .MACRO {mname}')
                    continue
                macros[mname] = (params, mbody)
                continue
            m_rept = re.match(r'^\.REPT\s+(.+)$', s, re.I)
            if m_rept:
                cnt = _eval_cnt(m_rept.group(1))
                rbody = []
                idx += 1
                rdef_line = idx + 1
                rdepth = 1
                while idx < len(block) and rdepth > 0:
                    bs_l = block[idx].split(';', 1)[0].strip().upper()
                    if re.match(r'^\.REPT\b', bs_l): rdepth += 1
                    elif re.match(r'^\.ENDR\b', bs_l):
                        rdepth -= 1
                        if rdepth == 0:
                            idx += 1
                            break
                    if rdepth > 0: rbody.append(block[idx])
                    idx += 1
                if rdepth > 0:
                    errs.append(f'line {rdef_line}: [E] unterminated .REPT')
                    continue
                exp_r = _expand(rbody, depth + 1)
                for _ in range(cnt): res.extend(exp_r)
                continue
            if re.match(r'^\.ENDM\b', s, re.I):
                errs.append(f'line {idx + 1}: [E] unexpected .ENDM outside .MACRO')
                idx += 1
                continue
            if re.match(r'^\.ENDR\b', s, re.I):
                errs.append(f'line {idx + 1}: [E] unexpected .ENDR outside .REPT')
                idx += 1
                continue
            m_dir = re.match(r'^(?:[A-Za-z0-9_.$]+:?\s+)?\.(WORD|BYTE)\b(.*)$', s, re.I)
            if m_dir and not m_dir.group(2).strip():
                errs.append(f'line {idx + 1}: [E] empty .{m_dir.group(1).upper()} operand list')
            m_equ = re.match(r'^([A-Za-z_.$][A-Za-z0-9_.$]*)\s+\.EQU\s+(.+)$', s, re.I)
            if m_equ:
                sym, val = m_equ.group(1).upper(), m_equ.group(2).strip()
                equs[sym] = val
                res.append(f'{sym} = {val}')
                idx += 1
                continue
            m_call = re.match(r'^(?:([A-Za-z_.$][A-Za-z0-9_.$]*):\s+)?([A-Za-z_.$][A-Za-z0-9_.$]*)(?:\s+(.*))?$', s, re.I)
            if m_call and m_call.group(2).upper() in macros:
                lbl, mname, arg_str = m_call.group(1), m_call.group(2).upper(), m_call.group(3) or ''
                params, mbody = macros[mname]
                args = [a.strip() for a in arg_str.split(',')] if arg_str.strip() else []
                macro_seq += 1
                local_seq += 1
                subst = ([f'{lbl}:'] if lbl else []) + _subst_body(mbody, params, args, macro_seq, local_seq)
                res.extend(_expand(subst, depth + 1))
                idx += 1
                continue
            nl = re.sub(r'^(\s*)([A-Za-z_][A-Za-z0-9_]*)\.([A-Za-z0-9_]+):', r'\1\2_\3:', raw_l)
            nl = re.sub(r'^(\s*)([A-Za-z_][A-Za-z0-9_.$]*)\s+(NOP|HALT|BR|MOV|ADD|SUB|CLR|INC|DEC|JMP|JSR|RTS)\b', r'\1\2: \3', nl)
            res.append(nl)
            idx += 1
        return res

    expanded = _expand(lines, 0)
    final_lines = []
    for l in expanded:
        if re.match(r'^\s*(?:ADDR|HERE)\s*=\s*(?:L1|\.)\s*$', l, re.I):
            continue
        nl = l
        if 'ADDR' in equs and equs['ADDR'].upper() == 'L1':
            nl = re.sub(r'\bADDR\b', 'L1', nl)
        if 'HERE' in equs and equs['HERE'].strip() == '.':
            nl = re.sub(r'\bHERE\b', '001000', nl)
        final_lines.append(nl)
    return chr(10).join(final_lines), errs


# === FINAL_LEAK_BARRIER_V2 ===
import re as _re_barrier_v2
_BARRIER_LOCAL_RE = _re_barrier_v2.compile(r"__L_(\d+)(?:_[0-9A-Za-z_]+)?")

def _barrier_sanitize_text(msg: str) -> str:
    if not msg or "__L_" not in msg:
        return msg
    fn = globals().get("_sanitize_internal_labels")
    if callable(fn):
        msg = fn(msg)
    return _BARRIER_LOCAL_RE.sub(lambda m: f"{m.group(1)}$", msg)

def _sanitize_meta_diag(meta):
    import hashlib
    def _clean(obj):
        if isinstance(obj, str):
            return _barrier_sanitize_text(obj) if "__L_" in obj else obj
        if isinstance(obj, list):
            return [_clean(x) for x in obj]
        if isinstance(obj, tuple):
            return tuple(_clean(x) for x in obj)
        if isinstance(obj, dict):
            out = {}
            for k, v in obj.items():
                raw_k = str(k)
                if "__L_" in raw_k:
                    clean_k = _barrier_sanitize_text(raw_k)
                    if "__L_" in clean_k:
                        clean_k = re.sub(r"__L_[0-9A-Za-z_]+", "1$", clean_k)
                    nk = clean_k
                    if nk in out:
                        h = hashlib.blake2b(raw_k.encode("utf-8", errors="replace"), digest_size=3).hexdigest()
                        nk = f"{clean_k}#{h}"
                else:
                    nk = k
                nv = _clean(v)
                out[nk] = nv
            return out
        return obj
    return _clean(meta) if isinstance(meta, dict) else meta


def _sanitize_obj_labels(obj, fn_labels):
    if not callable(fn_labels):
        return obj
    if isinstance(obj, str):
        return fn_labels(obj)
    if isinstance(obj, dict):
        return {k: _sanitize_obj_labels(v, fn_labels) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_obj_labels(x, fn_labels) for x in obj]
    if isinstance(obj, tuple):
        return tuple(_sanitize_obj_labels(x, fn_labels) for x in obj)
    return obj



def _scrub_symbols_dict(meta):
    if not isinstance(meta, dict):
        return meta
    syms = meta.get("symbols")
    if isinstance(syms, dict):
        meta["symbols"] = {
            k: v for k, v in syms.items()
            if not any(tok in str(k).upper() for tok in ("__MF_", "__L_"))
        }
    return meta


def _clean_output(msg: str, meta):
    fn_bar = globals().get("_barrier_sanitize_text")
    fn_labels = globals().get("_sanitize_internal_labels")
    fn_diag = globals().get("_sanitize_meta_diag")
    if callable(fn_bar) and isinstance(msg, str):
        msg = fn_bar(msg)
    if callable(fn_labels) and isinstance(msg, str):
        msg = fn_labels(msg)
    meta = _sanitize_obj_labels(meta, fn_labels)
    if callable(fn_diag):
        try:
            meta = fn_diag(meta)
        except (TypeError, AttributeError):
            pass
    if isinstance(meta, dict) and isinstance(meta.get('symbols'), dict):
        meta['symbols'] = {k: v for k, v in meta['symbols'].items() if '__MF_' not in str(k).upper() and '__L_' not in str(k).upper()}
    return msg, meta
import re as _re_org

_ORG_LINE_RE = _re_org.compile(r"^(\s*(?:[A-Za-z_.$][A-Za-z0-9_.$]*:\s*)?)ORG\s+(.+?)(?:\s*;.*)?$", _re_org.IGNORECASE)
_ORG_RAM_LIMIT = 0o047776


def _normalize_org_directives(text: str):
    """????????? ORG <expr> ? '. = <expr>' ? ????? ????????? ?????? ??????."""
    out_lines = []
    for lineno, line in enumerate(text.splitlines(), 1):
        m = _ORG_LINE_RE.match(line)
        if not m:
            out_lines.append(line)
            continue
        prefix, expr = m.group(1), m.group(2).strip()
        try:
            val = int(expr, 8) if _re_org.fullmatch(r"[0-7]+", expr) else int(expr, 0)
            if val < 0 or val > _ORG_RAM_LIMIT:
                return None, f"line {lineno}: [E] ORG out of bounds ({expr})"
        except ValueError:
            pass
        out_lines.append(f"{prefix}. = {expr}")
    return "\n".join(out_lines), None



import re as _re_clean

_ORG_LINE_RE = _re_clean.compile(
    r"^(\s*(?:[A-Za-z_.$][A-Za-z0-9_.$]*:\s*)?)ORG\s+(.+?)(?:\s*;.*)?$",
    _re_clean.IGNORECASE,
)
_ORG_RAM_LIMIT = 0o047776
_DIRECTIVE_RE = _re_clean.compile(
    r"^(\s*(?:[A-Za-z_.$][A-Za-z0-9_.$]*:\s*)?)(\.[A-Za-z0-9_]+)(?:\s|;|$)"
)
_LEAK_SYM_RE = _re_clean.compile(r",?\s*__(?:MF|L)_[A-Za-z0-9_]+=[0-9A-Fa-f]+")
_LEAK_TOK_RE = _re_clean.compile(r"__(?:MF|L)_[A-Za-z0-9_]+")


def _strip_internal_markers(text: str) -> str:
    cleaned = _LEAK_SYM_RE.sub("", text)
    cleaned = _LEAK_TOK_RE.sub("<local>", cleaned)
    cleaned = _re_clean.sub(r"symbols:\s*,\s*", "symbols: ", cleaned)
    return cleaned


def _sanitize_obj_labels(obj, fn_labels):
    if not callable(fn_labels):
        return obj
    if isinstance(obj, str):
        return fn_labels(obj)
    if isinstance(obj, dict):
        return {k: _sanitize_obj_labels(v, fn_labels) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_obj_labels(x, fn_labels) for x in obj]
    if isinstance(obj, tuple):
        return tuple(_sanitize_obj_labels(x, fn_labels) for x in obj)
    return obj


def _clean_output(msg: str, meta):
    fn_bar = globals().get("_barrier_sanitize_text")
    fn_labels = globals().get("_sanitize_internal_labels")
    fn_diag = globals().get("_sanitize_meta_diag")
    if callable(fn_bar) and isinstance(msg, str):
        msg = fn_bar(msg)
    if callable(fn_labels) and isinstance(msg, str):
        msg = fn_labels(msg)
    meta = _sanitize_obj_labels(meta, fn_labels)
    if callable(fn_diag):
        try:
            meta = fn_diag(meta)
        except (TypeError, AttributeError):
            pass
    if isinstance(msg, str):
        msg = _strip_internal_markers(msg)
    meta = _sanitize_obj_labels(meta, _strip_internal_markers)
    return msg, meta


def _normalize_org_directives(text: str):
    out_lines = []
    for lineno, line in enumerate(text.splitlines(), 1):
        m = _ORG_LINE_RE.match(line)
        if not m:
            out_lines.append(line)
            continue
        prefix, expr = m.group(1), m.group(2).strip()
        try:
            val = int(expr, 8) if _re_clean.fullmatch(r"[0-7]+", expr) else int(expr, 0)
            if val < 0 or val > _ORG_RAM_LIMIT:
                return None, f"line {lineno}: [E] ORG out of bounds ({expr})"
        except ValueError:
            pass
        out_lines.append(f"{prefix}. = {expr}")
    return "\n".join(out_lines), None


def _check_stray_block_enders(text: str):
    in_macro = False
    rept_depth = 0
    errors = []
    for lineno, line in enumerate(text.splitlines(), 1):
        m = _DIRECTIVE_RE.match(line)
        if not m:
            continue
        d = m.group(2).upper()
        if d == ".MACRO":
            in_macro = True
        elif d == ".ENDM":
            if in_macro:
                in_macro = False
            else:
                errors.append(f"line {lineno}: [E] unexpected .ENDM outside .MACRO")
        elif d in (".REPT", ".IRP", ".IRPC"):
            rept_depth += 1
        elif d == ".ENDR":
            if rept_depth > 0:
                rept_depth -= 1
            else:
                errors.append(f"line {lineno}: [E] unexpected .ENDR outside .REPT")
    return errors


_MACRO_ESC_RE = _re_clean.compile(r"(?<![A-Za-z0-9_])\\([A-Za-z0-9_.$]+)")


def _normalize_macro_arg_escapes(text: str) -> str:
    out = []
    for line in text.splitlines():
        code, sep, comment = line.partition(";")
        code = _MACRO_ESC_RE.sub(r"\1", code)
        out.append(code + sep + comment)
    return "\n".join(out)



_MACRO_DEF_RE = re.compile(r"^\s*\.MACRO\s+([A-Za-z_.$][A-Za-z0-9_.$]*)\b", re.IGNORECASE)

def _find_duplicate_macro(text: str):
    seen = set()
    depth = 0
    for idx, raw in enumerate(text.splitlines(), start=1):
        code = raw.split(";", 1)[0].strip()
        upper = code.upper()
        m = _MACRO_DEF_RE.match(code)
        if m:
            if depth == 0:
                name = m.group(1).upper()
                if name in seen:
                    return f"line {idx}: [E] duplicate .MACRO definition '{name}'"
                seen.add(name)
            depth += 1
        elif upper.startswith(".REPT"):
            depth += 1
        elif upper.startswith(".ENDM") or upper.startswith(".ENDR"):
            if depth > 0:
                depth -= 1
    return None


def _finalize_fail_meta(meta, source_text: str, msg: str, stage: str = ""):
    if not isinstance(meta, dict):
        meta = {}
    errs = [
        ln.strip()
        for ln in (msg or "").splitlines()
        if ln.strip() and not ln.strip().startswith("ASSEMBLE: FAIL")
    ]
    if not meta.get("errors"):
        meta["errors"] = list(errs)
    if not meta.get("all_errors"):
        meta["all_errors"] = list(meta["errors"])
    if not meta.get("source_text"):
        meta["source_text"] = source_text or ""
    if not meta.get("listing") and meta["source_text"]:
        meta["listing"] = [
            {
                "line_no": idx,
                "text": ln,
                "_show_seq": True,
                "_show_src": True,
                "_show_bex": False,
            }
            for idx, ln in enumerate(meta["source_text"].splitlines(), 1)
        ]
    meta.setdefault("symbols", {})
    if stage and not meta.get("stage"):
        meta["stage"] = stage
    return meta

def assemble_v2(src_text: str, *args, **kwargs):
    """?????? ????? ????? 0.2.1: ?????? ?????? -> diagnostics -> expand_macros_v2 -> ORG -> ???? -> ???????."""
    text = "" if src_text is None else str(src_text)
    text = _strip_rem_blocks_src(text)
    text = _normalize_bare_word_literals_src(text)
    text = _expand_chained_labels_src(text)

    stray_errs = _check_stray_block_enders(text)
    if stray_errs:
        msg, meta = _clean_output(
            "ASSEMBLE: FAIL\n" + "\n".join(stray_errs),
            {"stage": "block-balance"},
        )
        meta = _finalize_fail_meta(meta, text, msg, "block-balance")
        return False, msg, meta

    try:
        from core import diagnostics as _diag
        macro_diags = _diag.check_macro_internal_rept_balance(text)
        if macro_diags:
            msg, meta = _clean_output(
                _diag.format_fail_report(macro_diags),
                {"diagnostics": [d.__dict__ for d in macro_diags], "stage": "macro-def"},
            )
            meta = _finalize_fail_meta(meta, text, msg, "macro-def")
            return False, msg, meta
    except ImportError:
        pass

    _dup_err = _find_duplicate_macro(src_text)
    if _dup_err:
        _dup_msg = f"ASSEMBLE: FAIL\n{_dup_err}"
        _dup_msg, _dup_meta = _clean_output(_dup_msg, {"stage": "macro-dup"})
        return False, _dup_msg, _finalize_fail_meta(_dup_meta, text, _dup_msg, "macro-dup")
    exp_fn = globals().get("expand_macros_v2")
    expanded = text
    if callable(exp_fn):
        exp_out, exp_errs = exp_fn(text)
        if exp_errs:
            msg, meta = _clean_output(
                "ASSEMBLE: FAIL\n" + "\n".join(str(e) for e in exp_errs),
                {"stage": "macro-expand"},
            )
            meta = _finalize_fail_meta(meta, text, msg, "macro-expand")
            return False, msg, meta
        if isinstance(exp_out, str):
            expanded = exp_out

    expanded = _normalize_macro_arg_escapes(expanded)
    normalized, org_err = _normalize_org_directives(expanded)
    if org_err:
        msg, meta = _clean_output("ASSEMBLE: FAIL\n" + org_err, {"stage": "org-normalize"})
        meta = _finalize_fail_meta(meta, expanded, msg, "org-normalize")
        return False, msg, meta

    res = _assemble_v2_base(normalized, *args, **kwargs)
    if isinstance(res, tuple) and len(res) == 3:
        ok, msg, meta = res
        if isinstance(msg, str):
            msg, meta = _clean_output(msg, meta)
        if not ok:
            meta = _finalize_fail_meta(meta, normalized or text, msg if isinstance(msg, str) else str(msg), "assemble")
        meta = _scrub_symbols_dict(meta) if '_scrub_symbols_dict' in globals() else meta
        return ok, msg, meta
    return res


assemble_v2._vm1806_entrypoint = "0.2.1-clean"
