from dataclasses import dataclass
import re
from typing import Dict, List, Optional, Tuple
from isa_1806 import INSTR_TABLE, REG_MAP, BRANCH_MNEMONICS
from macro_engine_1806 import FrameItem
from sym_cond_1806 import SymbolTable, _eval_simple_expr
try:
    from core.sections_1806 import AssemblyTracker
except ImportError:
    try:
        from sections_1806 import AssemblyTracker
    except ImportError:
        AssemblyTracker = object  # type: ignore[misc,assignment]

_LABEL_DEF_RE = re.compile(r"^([A-Za-zА-Яа-я_][A-Za-zА-Яа-я0-9_]*)\s*:(.*)$")

@dataclass
class ListingLine:
    addr: int
    word: Optional[int]
    line_no: int
    text: str
    origin: str

@dataclass
class CodegenResult:
    ok: bool
    entry: int
    words: Dict[int, int]
    symbols: Dict[str, int]
    listing: List[ListingLine]
    errors: List[str]

def _parse_reg(tok: str) -> Optional[int]:
    up = tok.strip().upper()
    if up in REG_MAP:
        return REG_MAP[up]
    return None

def _parse_operand_mode(op: str, syms: Dict[str, int], dot: int) -> Tuple[int, Optional[int], Optional[str]]:
    """Возвращает (mode_0_7, ext_word_or_None, err)."""
    s = op.strip()
    if not s:
        return 0, None, "empty operand"

    # Непосредственный операнд #imm
    if s.startswith("#"):
        val, err = _eval_simple_expr(s[1:], syms, dot)
        if err:
            return 0, None, err
        return 0o27, val & 0xFFFF, None

    # Косвенный абсолютный @#addr
    if s.startswith("@#"):
        val, err = _eval_simple_expr(s[2:], syms, dot)
        if err:
            return 0, None, err
        return 0o37, val & 0xFFFF, None

    # Регистр Rn
    r = _parse_reg(s)
    if r is not None:
        return r, None, None

    # @Rn
    if s.startswith("@"):
        inner = s[1:].strip()
        r_ind = _parse_reg(inner)
        if r_ind is not None:
            return 0o10 | r_ind, None, None

    # (Rn)+ / @(Rn)+ / -(Rn) / @-(Rn)
    m_post = re.fullmatch(r"(@?)\(\s*([A-Za-z0-9_]+)\s*\)\s*\+", s)
    if m_post:
        ind = bool(m_post.group(1))
        r_p = _parse_reg(m_post.group(2))
        if r_p is None:
            return 0, None, f"bad register in '{s}'"
        return (0o30 if ind else 0o20) | r_p, None, None

    m_pre = re.fullmatch(r"(@?)-\s*\(\s*([A-Za-z0-9_]+)\s*\)", s)
    if m_pre:
        ind = bool(m_pre.group(1))
        r_p = _parse_reg(m_pre.group(2))
        if r_p is None:
            return 0, None, f"bad register in '{s}'"
        return (0o50 if ind else 0o40) | r_p, None, None

    # (Rn)
    m_par = re.fullmatch(r"\(\s*([A-Za-z0-9_]+)\s*\)", s)
    if m_par:
        r_p = _parse_reg(m_par.group(1))
        if r_p is None:
            return 0, None, f"bad register in '{s}'"
        return 0o10 | r_p, None, None

    # X(Rn) / @X(Rn)
    m_idx = re.fullmatch(r"(@?)([^(]+)\(\s*([A-Za-z0-9_]+)\s*\)", s)
    if m_idx:
        ind = bool(m_idx.group(1))
        expr, reg_tok = m_idx.group(2).strip(), m_idx.group(3).strip()
        r_p = _parse_reg(reg_tok)
        if r_p is None:
            return 0, None, f"bad register in '{s}'"
        val, err = _eval_simple_expr(expr, syms, dot)
        if err:
            return 0, None, err
        return (0o70 if ind else 0o60) | r_p, val & 0xFFFF, None

    # Символ / адрес (PC-относительный в pass 2)
    val, err = _eval_simple_expr(s, syms, dot)
    if err:
        return 0, None, err
    return 0o67, val & 0xFFFF, None

def _split_operands(rest: str) -> List[str]:
    if not rest.strip():
        return []
    parts, buf, depth, in_q = [], [], 0, ""
    for ch in rest:
        if ch in ('"', "'"):
            if not in_q:
                in_q = ch
            elif in_q == ch:
                in_q = ""
            buf.append(ch)
        elif not in_q and ch == "(":
            depth += 1
            buf.append(ch)
        elif not in_q and ch == ")":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif not in_q and depth == 0 and ch == ",":
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf).strip())
    return [p for p in parts if p != ""]


def _m11_eval_byte(tok: str, syms: dict, pc: int) -> int:
    s = tok.strip()
    def _norm_radix(v: str) -> str:
        v = re.sub(r'\^[Bb]([01]+)', lambda m: str(int(m.group(1), 2)), v)
        v = re.sub(r'\^[Xx]([0-9A-Fa-f]+)', lambda m: str(int(m.group(1), 16)), v)
        v = re.sub(r'\^[Oo]([0-7]+)', lambda m: str(int(m.group(1), 8)), v)
        v = re.sub(r'\^[Dd]([0-9]+)', lambda m: str(int(m.group(1), 10)), v)
        return v
    s = _norm_radix(s)
    if s == ".":
        return pc
    if s in syms:
        return int(syms[s])
    # ????????????/hex/?????????? ???????? ? ??????? ?????????
    expr = re.sub(r"\b0([0-7]+)\b", lambda m: str(int(m.group(1), 8)), s)
    expr = expr.replace(".", str(pc))
    env = {k: int(v) for k, v in syms.items() if isinstance(v, (int, float))}
    if "\x00" in expr or "\x00" in s:
        return 0
    try:
        val = eval(expr, {"__builtins__": {}}, env)
        if isinstance(val, bool):
            return int(val)
        if isinstance(val, (int, float)):
            return int(val)
        return 0
    except Exception:
        try:
            norm = _norm_radix(s).strip()
            if not norm or "\x00" in norm:
                return 0
            return int(norm, 0)
        except Exception:
            return 0

def _store_word(words_buf, addr_idx, val):
    if isinstance(words_buf, dict):
        words_buf[addr_idx] = val
        return
    if addr_idx < 0:
        return
    if addr_idx >= len(words_buf):
        words_buf.extend([0] * (addr_idx - len(words_buf) + 1))
    words_buf[addr_idx] = val

def assemble_two_pass(
    items: List[FrameItem],
    sym_table: SymbolTable,
    origin: int = 0o1000,
    strict_even_reg_pairs: bool = True,
    tracker: Optional[object] = None,
) -> CodegenResult:
    errors: List[str] = list(sym_table.errors)
    syms: Dict[str, int] = dict(sym_table.values)
    entry = origin & 0xFFFF

    # Разбираем строки на (FrameItem, label_or_None, mnemonic, operands_str)
    parsed: List[Tuple[FrameItem, Optional[str], str, str]] = []
    for it in items:
        txt = it.text.strip()
        if not txt:
            continue
        lbl = None
        m = _LABEL_DEF_RE.match(txt)
        if m:
            lbl = m.group(1)
            txt = m.group(2).strip()
        if not txt:
            parsed.append((it, lbl, "", ""))
            continue
        parts = txt.split(None, 1)
        parsed.append((it, lbl, parts[0].upper(), parts[1] if len(parts) > 1 else ""))

    # Проход 1: раскладка адресов и меток
    pc = origin & 0xFFFF
    layout: List[Tuple[int, FrameItem, str, str]] = []
    for it, lbl, mnem, op_str in parsed:
        if mnem == ".EVEN" and (pc & 1):
            pc = (pc + 1) & 0xFFFF
        if mnem == ".WORD" and (pc & 1):
            # ???????????? .WORD ?? ??????? ????? (??? ????????????? ???????? ?? ??????/??????????????)
            pc = (pc + 1) & 0xFFFF
        if lbl:
            if lbl.upper() in syms and syms[lbl.upper()] != pc:
                errors.append(f"line {it.line_no}: [M] duplicate label '{lbl}'")
            else:
                syms[lbl.upper()] = pc
        if not mnem:
            continue
        if mnem == ".ORG":
            val, err = _eval_simple_expr(op_str, syms, pc)
            if err:
                errors.append(f"line {it.line_no}: {err}")
            else:
                pc = val & 0xFFFF
            layout.append((pc, it, mnem, op_str))
            continue
        if mnem == ".EVEN":
            layout.append((pc, it, mnem, op_str))
            continue
        if mnem == ".WORD":
            ops = _split_operands(op_str)
            layout.append((pc, it, mnem, op_str))
            pc = (pc + 2 * max(1, len(ops))) & 0xFFFF
            continue
        if mnem in (".", ".="):
            expr_s = (op_str or "").lstrip("=").strip()
            val, err = _eval_simple_expr(expr_s, syms, pc)
            if err:
                errors.append(f"line {it.line_no}: {err}")
            else:
                if val & 1:
                    errors.append(f"line {it.line_no}: [A] odd location counter ({val})")
                else:
                    pc = val & 0xFFFF
            continue
        if mnem == ".BLKW":
            cnt, err = _eval_simple_expr(op_str or "1", syms, pc)
            if err:
                errors.append(f"line {it.line_no}: {err}")
                cnt = 1
            elif cnt is not None and cnt <= 0:
                errors.append(f"line {it.line_no}: [B] invalid .BLKW count ({cnt})")
                cnt = 1
            layout.append((pc, it, mnem, op_str))
            pc = (pc + 2 * cnt) & 0xFFFF
            continue
        if mnem == ".BLKB":
            cnt, err = _eval_simple_expr(op_str or "1", syms, pc)
            if err:
                errors.append(f"line {it.line_no}: {err}")
                cnt = 1
            layout.append((pc, it, mnem, op_str))
            pc = (pc + cnt) & 0xFFFF
            continue
        if mnem in (".ASCIIZ", ".ASCIZ", ".ASCII", ".BYTE", ".ODD", ".END", ".ASECT", ".CSECT", ".PSECT"):
            if mnem == ".END":
                break
            if mnem in (".ASECT", ".CSECT", ".PSECT"):
                sec_name = (op_str.split(",", 1)[0].strip() or "DEFAULT").upper()
                if tracker is not None and hasattr(tracker, "sections"):
                    sec_obj = tracker.sections.get(sec_name)
                    if sec_obj is None:
                        start_pc = pc if sec_name == "DEFAULT" else (pc + (pc & 1))
                        from core.sections_1806 import SectionState
                        sec_obj = SectionState(name=sec_name, kind=mnem.lstrip("."), pc=start_pc)
                        tracker.sections[sec_name] = sec_obj
                    tracker.current_section = sec_name
                    pc = sec_obj.pc
                else:
                    _sec_pcs = globals().setdefault("_M11_SEC_PCS", {})
                    if sec_name not in _sec_pcs:
                        _sec_pcs[sec_name] = pc if sec_name == "DEFAULT" else (pc + (pc & 1))
                    pc = _sec_pcs[sec_name]
            n_bytes = 0
            if mnem == ".ODD":
                n_bytes = 0 if (pc & 1) else 1
            elif mnem == ".BYTE":
                n_bytes = sum(1 for t in _split_operands(op_str) if t.strip())
            elif mnem == ".ASCII":
                # _UNTERMINATED_STR_GUARD
                s = op_str.strip()
                if s and s[0] in (chr(34), chr(39)):
                    if not (len(s) >= 2 and s[-1] == s[0]):
                        errors.append(f"line {it.line_no}: [E] unterminated string literal")
                    else:
                        s = s[1:-1]
                n_bytes = len(s.encode("latin-1", errors="replace"))
            layout.append((pc, it, mnem, op_str))
            pc = (pc + n_bytes) & 0xFFFF
            continue

        if mnem.endswith(":") and not op_str:
            lbl_name = mnem[:-1].strip().upper()
            if lbl_name:
                if lbl_name in syms and syms[lbl_name] != pc:
                    errors.append(f"line {it.line_no}: [M] duplicate label '{lbl_name}'")
                else:
                    syms[lbl_name] = pc
            continue
        # --- v8_local_colon_fix ---
        _consumed_local = False
        while mnem.startswith('__L_') and mnem.endswith(':'):
            _consumed_local = True
            _lbl_key = mnem[:-1].strip().upper()
            if _lbl_key and _lbl_key not in syms:
                syms[_lbl_key] = pc
            if op_str:
                _parts = op_str.strip().split(None, 1)
                mnem = _parts[0].upper()
                op_str = _parts[1] if len(_parts) > 1 else ""
            else:
                mnem = ""
                op_str = ""
                break
        if _consumed_local and not mnem:
            continue
        spec = INSTR_TABLE.get(mnem)
        if spec is None:
            if mnem.startswith("__L_"):
                _lbl_key = mnem.rstrip(":").strip().upper()
                if _lbl_key and _lbl_key not in syms:
                    syms[_lbl_key] = pc
                continue
            _m_up = str(mnem).strip().upper()
            if _m_up in {".PAGE", ".TITLE", ".SBTTL", ".LIST", ".NLIST", ".GLOBL", ".WEAK"} or _m_up == ":":
                continue
            errors.append(f"line {it.line_no}: [{'D' if str(mnem).lstrip().startswith('.') else 'O'}] unknown mnemonic '{mnem}'")
            continue
        layout.append((pc, it, mnem, op_str))
        if tracker is not None and hasattr(tracker, "record_line_pc"):
            tracker.record_line_pc(it.line_no, pc)
        if pc & 1:
            errors.append(f"line {it.line_no}: [A] odd instruction address ({pc:06o})")
        ops = _split_operands(op_str)
        ext_words = 0
        if spec.kind == "double":
            for op in ops[:2]:
                mode, ext, _ = _parse_operand_mode(op, syms, pc)
                if ext is not None:
                    ext_words += 1
        elif spec.kind in ("single", "jsr"):
            target_op = ops[-1] if ops else ""
            mode, ext, _ = _parse_operand_mode(target_op, syms, pc)
            if ext is not None:
                ext_words += 1
        pc = (pc + 2 + 2 * ext_words) & 0xFFFF

    # Проход 2: генерация машинного кода
    words: Dict[int, int] = {}
    listing: List[ListingLine] = []
    for addr, it, mnem, op_str in layout:
        if mnem in (".ORG", ".EVEN"):
            listing.append(ListingLine(addr, None, it.line_no, it.text, it.origin))
            continue
        ops = _split_operands(op_str)
        if mnem == ".WORD":
            cur = addr
            for op in ops:
                val, err = _eval_simple_expr(op, syms, cur)
                if err:
                    errors.append(f"line {it.line_no}: {err}")
                    val = 0
                words[cur] = val & 0xFFFF
                listing.append(ListingLine(cur, words[cur], it.line_no, it.text, it.origin))
                cur = (cur + 2) & 0xFFFF
            continue
        if mnem == ".BLKW":
            cnt, _ = _eval_simple_expr(op_str or "1", syms, addr)
            for k in range(max(0, cnt or 0)):
                words[(addr + 2 * k) & 0xFFFF] = 0
            listing.append(ListingLine(addr, 0, it.line_no, it.text, it.origin))
            continue
        if mnem == ".BLKB":
            listing.append(ListingLine(addr, None, it.line_no, it.text, it.origin))
            continue
        if mnem in (".ASECT", ".CSECT", ".PSECT"):
            continue
        if mnem == ".ODD":
            if not (addr & 1):
                addr = (addr + 1) & 0xFFFF
            continue
        if mnem == ".BYTE":
            for tok in _split_operands(op_str):
                tok = tok.strip()
                if not tok:
                    continue
                val = _m11_eval_byte(tok, syms, addr)
                if val is not None and (val < -128 or val > 255):
                    errors.append(f"line {it.line_no}: [T] byte value out of range ({val})")
                even = addr & ~1
                cur = words.get(even, 0)
                words[even] = ((cur & 0x00FF) | (val << 8)) if (addr & 1) else ((cur & 0xFF00) | val)
                addr += 1
            continue
        if mnem == ".ASCII":
            s = op_str.strip()
            if len(s) >= 2 and s[0] == s[-1] and s[0] in (chr(34), chr(39)):
                s = s[1:-1]
            for ch in s.encode("latin-1", errors="replace"):
                even = addr & ~1
                cur = words.get(even, 0)
                words[even] = ((cur & 0x00FF) | (ch << 8)) if (addr & 1) else ((cur & 0xFF00) | ch)
                addr += 1
            continue
        if mnem in (".ASCIZ", ".ASCIIZ"):
            s_lit = op_str.strip()
            if s_lit and s_lit[0] in ('"', "'") and not (len(s_lit) >= 2 and s_lit[-1] == s_lit[0]):
                errors.append(f"line {it.line_no}: [E] unterminated string literal")
            raw = s_lit[1:-1] if len(s_lit) >= 2 and s_lit[0] == s_lit[-1] and s_lit[0] in ('"', "'") else ""
            data = raw.encode("ascii", errors="replace") + b"\x00"
            raw = raw.replace(chr(34)*2, chr(34))
            data = raw.encode("ascii", errors="replace") + b"\x00"
            for idx in range(0, len(data), 2):
                lo = data[idx]
                hi = data[idx + 1] if idx + 1 < len(data) else 0
                words[(addr + idx) & 0xFFFF] = (hi << 8) | lo
            listing.append(ListingLine(addr, words.get(addr), it.line_no, it.text, it.origin))
            addr = (addr + len(data)) & 0xFFFF
            continue

        spec = INSTR_TABLE[mnem]
        word = spec.base_opcode
        ext_list: List[int] = []

        if spec.kind in ("zero", "flag", "special"):
            pass
        elif mnem == "RTS":
            ops_txt = (getattr(it, "operands", None) or "").strip()
            if not ops_txt:
                reg = 7
            else:
                m_reg = re.match(r"^(?:R([0-7])|PC|SP|CP|([0-7]))$", ops_txt, re.I)
                if not m_reg:
                    errors.append(f"line {it.line_no}: [Q] RTS requires register")
                    reg = 7
                elif ops_txt.upper() == "PC":
                    reg = 7
                elif ops_txt.upper() == "SP":
                    reg = 6
                else:
                    reg = int(m_reg.group(1) or m_reg.group(2))
            word = 0o000200 | (reg & 7)
        elif mnem in ("EMT", "TRAP", "MARK"):
            val, err = _eval_simple_expr(ops[0] if ops else "0", syms, addr)
            if err:
                errors.append(f"line {it.line_no}: {err}")
            else:
                word |= (val & 0xFF)
        elif mnem == "SOB":
            if len(ops) != 2:
                errors.append(f"line {it.line_no}: [Q] SOB requires reg, offset")
            else:
                r = _parse_reg(ops[0])
                tgt, err = _eval_simple_expr(ops[1], syms, addr + 2)
                if r is None or err:
                    errors.append(f"line {it.line_no}: [Q] bad SOB operands")
                else:
                    disp_raw = (tgt - (addr + 2)) // 2
                    if not (-63 <= disp_raw <= 0):
                        errors.append(f"line {it.line_no}: [A] SOB offset out of range ({disp_raw})")
                    word |= (r << 6) | (disp_raw & 0x3F)
        elif mnem in BRANCH_MNEMONICS:
            if len(ops) != 1:
                errors.append(f"line {it.line_no}: [Q] {mnem} requires target")
            else:
                tgt, err = _eval_simple_expr(ops[0], syms, addr + 2)
                if err:
                    errors.append(f"line {it.line_no}: {err}")
                else:
                    offset = (tgt - (addr + 2)) // 2
                    if not (-128 <= offset <= 127):
                        errors.append(f"line {it.line_no}: [A] branch offset out of range ({offset})")
                    word |= (offset & 0xFF)
        elif spec.kind == "single":
            if len(ops) != 1:
                errors.append(f"line {it.line_no}: [Q] {mnem} requires 1 operand")
            else:
                mode, ext, err = _parse_operand_mode(ops[0], syms, addr + 2)
                if mnem == "JMP" and err is None and (0 <= mode <= 7):
                    errors.append(f"line {it.line_no}: [R] JMP requires memory addressing mode")
                elif err:
                    errors.append(f"line {it.line_no}: {err}")
                word |= mode
                if ext is not None:
                    ext_list.append(ext)
        elif spec.kind == "jsr":
            if len(ops) != 2:
                errors.append(f"line {it.line_no}: JSR requires reg, dst")
            else:
                r = _parse_reg(ops[0])
                mode, ext, err = _parse_operand_mode(ops[1], syms, addr + 2)
                if ops[1].strip().startswith("#"):
                    err = "[I] immediate destination not allowed for JSR"
                if r is None:
                    errors.append(f"line {it.line_no}: [Q] bad JSR operands")
                elif err:
                    msg = err if err.startswith("[") else f"[Q] {err}"
                    errors.append(f"line {it.line_no}: {msg}")
                else:
                    word |= (r << 6) | mode
                    if ext is not None:
                        ext_list.append(ext)
        elif spec.kind in ("reg_src", "ext"):
            if len(ops) != 2:
                errors.append(f"line {it.line_no}: {mnem} requires 2 operands")
            else:
                if spec.kind == "ext":
                    src_mode, ext, err = _parse_operand_mode(ops[0], syms, addr + 2)
                    r_reg = _parse_reg(ops[1])
                    if r_reg is None or err:
                        errors.append(f"line {it.line_no}: bad {mnem} operands")
                    else:
                        if spec.even_reg_pair and strict_even_reg_pairs and (r_reg % 2 != 0):
                            errors.append(f"line {it.line_no}: {mnem} requires even register pair, got R{r_reg}")
                        word |= (r_reg << 6) | src_mode
                        if ext is not None:
                            ext_list.append(ext)
                else:
                    r_pair = _parse_reg(ops[0])
                    r_dst = _parse_reg(ops[1])
                    src_mode, ext, err = _parse_operand_mode(ops[0], syms, addr + 2)
                    if mnem == "XOR" and ops[0].strip().startswith("#"):
                        errors.append(f"line {it.line_no}: immediate source not allowed for XOR")
                    elif r_pair is None or r_dst is None or err:
                        errors.append(f"line {it.line_no}: bad {mnem} operands")
                    else:
                        if spec.even_reg_pair and strict_even_reg_pairs and (r_pair % 2 != 0):
                            errors.append(f"line {it.line_no}: {mnem} requires even register pair, got R{r_pair}")
                        word |= (r_dst << 6) | src_mode
                        if ext is not None:
                            ext_list.append(ext)
        elif spec.kind == "double":
            if len(ops) != 2:
                errors.append(f"line {it.line_no}: {mnem} requires 2 operands")
            else:
                if mnem == "XOR" and ops[0].strip().startswith("#"):
                    errors.append(f"line {it.line_no}: immediate source not allowed for XOR")
                if mnem == "MOV" and ops[1].strip().startswith("#"):
                    errors.append(f"line {it.line_no}: [I] immediate destination not allowed for MOV")
                m_src, e_src, err1 = _parse_operand_mode(ops[0], syms, addr + 2)
                cur_ext_pc = addr + 2 + (2 if e_src is not None else 0)
                m_dst, e_dst, err2 = _parse_operand_mode(ops[1], syms, cur_ext_pc)
                if err1 or err2:
                    errors.append(f"line {it.line_no}: {err1 or err2}")
                word |= (m_src << 6) | m_dst
                if e_src is not None:
                    ext_list.append(e_src)
                if e_dst is not None:
                    ext_list.append(e_dst)

        _store_word(words, addr, word & 0xFFFF)
        listing.append(ListingLine(addr, words[addr], it.line_no, it.text, it.origin))
        cur = (addr + 2) & 0xFFFF
        for ew in ext_list:
            _store_word(words, cur, ew & 0xFFFF)
            cur = (cur + 2) & 0xFFFF

    return CodegenResult(
        ok=len(errors) == 0,
        entry=entry,
        words=words,
        symbols=syms,
        listing=listing,
        errors=errors,
    )
