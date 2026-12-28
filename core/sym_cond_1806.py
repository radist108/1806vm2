from dataclasses import dataclass

import re

from typing import Dict, List, Optional, Tuple

from macro_engine_1806 import FrameItem

_ASSIGN_RE = re.compile(r"^([A-Za-zА-Яа-я_][A-Za-zА-Яа-я0-9_]*)\s*=\s*(.+)$")

_EQU_RE = re.compile(r"^\.EQU\s+([A-Za-zА-Яа-я_][A-Za-zА-Яа-я0-9_]*)\s*,\s*(.+)$", re.IGNORECASE)

@dataclass

class CondFrame:

    active: bool          # активна ли текущая ветка

    seen_true: bool       # была ли уже выполнена истинная ветка

    parent_active: bool   # был ли активен внешний уровень

    line_no: int

@dataclass

class SymbolTable:

    values: Dict[str, int]

    defined_at: Dict[str, int]

    errors: List[str]

    def define(self, name: str, val: int, line_no: int, allow_reassign: bool = False) -> bool:

        key = name.upper()

        if key in self.values and not allow_reassign:

            self.errors.append(f"line {line_no}: [M] duplicate symbol '{name}'")

            return False

        if not (0 <= val <= 0xFFFF):

            self.errors.append(f"line {line_no}: symbol '{name}' out of 16-bit range ({val})")

            val &= 0xFFFF

        self.values[key] = val

        self.defined_at.setdefault(key, line_no)

        return True

def _eval_simple_expr(expr: str, symbols: Dict[str, int], dot: int) -> Tuple[Optional[int], Optional[str]]:

    raw = (expr or "").strip()

    if not raw:

        return None, "empty expression"

    s = raw[1:].strip() if raw.startswith("@") else raw

    s = re.sub(r"(?<![A-Za-z0-9_])\.(?![A-Za-z0-9_])", str(dot), s)

    sym_map = symbols if isinstance(symbols, dict) else (getattr(symbols, "values", None) or {})

    def _sub_sym(mm: re.Match) -> str:

        tok = mm.group(0)

        for key in (tok, tok.upper()):

            if key in sym_map:

                return str(int(sym_map[key]) & 0xFFFF)

        return tok

    s_sub = re.sub(r"(?<![A-Za-z0-9_.])(?:LP\\$|[0-9]+\\$|[A-Za-z?-??-?_.][A-Za-z?-??-?0-9_.$]*)", _sub_sym, s, flags=re.IGNORECASE)

    def _norm_num(mm: re.Match) -> str:

        tok = mm.group(0)

        low = tok.lower()

        if low.startswith(("0x", "0o", "0b")):

            return str(int(tok, 0))

        if tok.startswith("0") and len(tok) > 1:

            return str(int(tok, 8))

        return tok

    s_num = re.sub(r"\b0[xXoObB][0-9A-Fa-f_]+\b|\b0[0-7_]+\b", _norm_num, s_sub)

    s_num = re.sub(r"\b([0-9]+)\.(?![0-9])", r"\1", s_num)
    def _repl_char_lit(mm: re.Match) -> str:
        ch = mm.group(1)
        if ch.startswith("\\") and len(ch) >= 2:
            esc_map = {"n": 10, "r": 13, "t": 9, "0": 0, "\\": 92, "\'": 39, '\"': 34}
            return str(esc_map.get(ch[1], ord(ch[1])))
        return str(ord(ch))

    s_num = re.sub(r"'((?:\\.|[^'\\]))'", _repl_char_lit, s_num)
    if not re.fullmatch(r"[0-9.+\-*/%&|^~() \t]+", s_num):

        if re.fullmatch(r"R(?:[89]|1[0-5])", raw.strip(), re.I):
            return None, f"[R] invalid register '{raw}'"
        return None, f"[U] unresolved or invalid expression '{raw}'"

    try:

        val = eval(s_num, {"__builtins__": {}}, {})

        if isinstance(val, bool):

            val = int(val)

        if isinstance(val, float) and val.is_integer():
            val = int(val)
        if not isinstance(val, int):

            return None, f"non-integer expression '{raw}'"

        return val & 0xFFFF, None

    except Exception as exc:

        clean_exc = re.sub(r"\s*\(<string>,\s*line\s+\d+\)", "", str(exc))
        return None, f"expression error in '{raw}': {clean_exc}"

_EQU_SYM_RE = re.compile(r"^([A-Za-z?-??-?_][A-Za-z?-??-?0-9_]*)\s+\.EQU\s+(.+)$", re.IGNORECASE)
_SET_ASG_RE = re.compile(r"^([A-Za-z?-??-?_][A-Za-z?-??-?0-9_]*)\s+\.(?:SET|ASSIGN)\s+(.+)$", re.IGNORECASE)


def filter_conditionals_and_collect_equ(

    items: List[FrameItem],

    initial_symbols: Optional[Dict[str, int]] = None,

    origin_dot: int = 0o1000,

) -> Tuple[List[FrameItem], SymbolTable]:

    syms = SymbolTable(

        values={k.upper(): v & 0xFFFF for k, v in (initial_symbols or {}).items()},

        defined_at={},

        errors=[],

    )

    cond_stack: List[CondFrame] = []

    kept: List[FrameItem] = []

    dot = origin_dot & 0xFFFF

    def _is_active() -> bool:

        return all(cf.active for cf in cond_stack)

    _known_syms = set(k.upper() for k in syms.values.keys())
    for _it in items:
        _raw = _it.text.split(';', 1)[0].strip()
        _m_lbl = re.match(r'^([A-Za-z?-??-?_.$][A-Za-z?-??-?0-9_.$]*)\s*:', _raw)
        if _m_lbl:
            _known_syms.add(_m_lbl.group(1).upper())
        _m_eq = re.match(r'^([A-Za-z?-??-?_.$][A-Za-z?-??-?0-9_.$]*)\s+\.(?:EQU|SET|ASSIGN)\b', _raw, re.IGNORECASE)
        if _m_eq:
            _known_syms.add(_m_eq.group(1).upper())

    def _cond_syms() -> Dict[str, int]:
        d = dict(syms.values)
        for _k in _known_syms:
            d.setdefault(_k, 1)
        return d

    for it in items:

        raw_no_cmt = it.text.split(';', 1)[0].strip()
        m_lead = re.match(r'^([A-Za-z?-??-?_.$][A-Za-z?-??-?0-9_.$]*):\s*(.*)$', raw_no_cmt)
        lead_label = m_lead.group(1) if m_lead else None
        txt = (m_lead.group(2).strip() if m_lead else raw_no_cmt)
        if not txt:
            if lead_label and _is_active():
                kept.append(FrameItem(frame_id=getattr(it, 'frame_id', 0), line_no=it.line_no, text=f'{lead_label}:', origin=it.origin))
            continue
        up = txt.upper()

        # Условные директивы работают даже внутри неактивных веток (для баланса стека)

        if up.startswith((".IFDEF", ".IFNDEF", ".IFDF", ".IFNDF")):

            is_ifndef = up.startswith((".IFNDEF", ".IFNDF"))

            sym_name = txt.split(None, 1)[1].strip().upper() if len(txt.split(None, 1)) > 1 else ""

            parent_act = _is_active()

            exists = (sym_name in syms.values) or (sym_name.upper() in _known_syms)

            cond = (not exists) if is_ifndef else exists

            cond_stack.append(CondFrame(parent_act and cond, parent_act and cond, parent_act, it.line_no))

            continue

        if up.startswith((".IFNB", ".IFB")):
            parts = txt.split(None, 1)
            kw = parts[0].upper()
            raw_arg = parts[1].strip() if len(parts) > 1 else ""
            if raw_arg.startswith("<") and raw_arg.endswith(">") and len(raw_arg) >= 2:
                raw_arg = raw_arg[1:-1].strip()
            parent_act = _is_active()
            if parent_act:
                is_non_blank = bool(raw_arg)
                cond = is_non_blank if kw == ".IFNB" else (not is_non_blank)
            else:
                cond = False
            cond_stack.append(CondFrame(parent_act and cond, parent_act and cond, parent_act, it.line_no))
            continue
        if re.match(r"^\.IF(?:T|F|TF)(?:\b|\s|;|$)", up):
            if not cond_stack:
                syms.errors.append(f"line {it.line_no}: {up.split()[0]} without matching .IF")
                continue
            cf = cond_stack[-1]
            kw_sub = re.match(r"^(\.IF(?:T|F|TF))", up).group(1)
            if cf.parent_active:
                if kw_sub == ".IFT":
                    cf.active = cf.seen_true
                elif kw_sub == ".IFF":
                    cf.active = not cf.seen_true
                elif kw_sub == ".IFTF":
                    cf.active = True
            continue

        if up.startswith((".IFEQ", ".IFNE", ".IFLT", ".IFGT", ".IFLE", ".IFGE", ".IFIDN", ".IFDIF", ".IF")):
            parts = txt.split(None, 1)
            kw = parts[0].upper()
            expr = parts[1].strip() if len(parts) > 1 else "0"
            parent_act = _is_active()
            cond = False
            if parent_act:
                pred = None
                rest_expr = expr
                if kw == ".IF":
                    m_pred = re.match(r"^(EQ|NE|LT|GT|LE|GE|IDN|DIF)\b(.*)$", expr, re.I)
                    if m_pred:
                        pred = m_pred.group(1).upper()
                        rest_expr = m_pred.group(2).strip()
                else:
                    pred = kw[3:]
                if pred in ("IDN", "DIF"):
                    m_pair = re.match(r"^<([^>]*)>\s*,\s*<([^>]*)>$", rest_expr)
                    if m_pair:
                        a, b = m_pair.group(1).strip(), m_pair.group(2).strip()
                    else:
                        ab = [x.strip() for x in rest_expr.split(",", 1)]
                        a, b = (ab[0], ab[1]) if len(ab) == 2 else (rest_expr, "")
                    eq_val = (a == b)
                    cond = eq_val if pred == "IDN" else (not eq_val)
                else:
                    val, err = _eval_simple_expr(rest_expr, _cond_syms(), dot)
                    if err:
                        syms.errors.append(f"line {it.line_no}: {err}")
                        cond = False
                    elif pred == "EQ":
                        cond = (val == 0)
                    elif pred == "NE":
                        cond = (val != 0)
                    elif pred == "LT":
                        cond = (val < 0)
                    elif pred == "GT":
                        cond = (val > 0)
                    elif pred == "LE":
                        cond = (val <= 0)
                    elif pred == "GE":
                        cond = (val >= 0)
                    else:
                        cond = (val != 0)
            cond_stack.append(CondFrame(parent_act and cond, parent_act and cond, parent_act, it.line_no))
            continue

        if up.startswith(".ELSE"):

            if not cond_stack:

                syms.errors.append(f"line {it.line_no}: .ELSE without matching .IF")

                continue

            cf = cond_stack[-1]

            if cf.parent_active:

                cf.active = not cf.seen_true

                cf.seen_true = True

            continue

        if up.startswith(".ENDC"):

            if not cond_stack:

                syms.errors.append(f"line {it.line_no}: .ENDC without matching .IF")

                continue

            cond_stack.pop()

            continue

        if not _is_active():

            continue

        if up.startswith(".ORG"):

            parts = txt.split(None, 1)

            if len(parts) == 2:

                val, err = _eval_simple_expr(parts[1], syms.values, dot)

                if err:

                    syms.errors.append(f"line {it.line_no}: {err}")

                else:

                    dot = val & 0xFFFF

            kept.append(it)

            continue

        m_equ = _EQU_RE.match(txt)

        if m_equ:

            name, expr = m_equ.group(1), m_equ.group(2)

            val, err = _eval_simple_expr(expr, syms.values, dot)

            if err:

                syms.errors.append(f"line {it.line_no}: {err}")

            else:

                syms.define(name, val, it.line_no, allow_reassign=False)

            continue

        m_set = _SET_ASG_RE.match(txt)
        if m_set:
            name, expr = m_set.group(1), m_set.group(2)
            val, err = _eval_simple_expr(expr, syms.values, dot)
            if err:
                syms.errors.append(f"line {it.line_no}: {err}")
            else:
                syms.define(name, val, it.line_no, allow_reassign=True)
            continue
        m_eq_sym = _EQU_SYM_RE.match(txt)
        if m_eq_sym:
            name, expr = m_eq_sym.group(1), m_eq_sym.group(2)
            val, err = _eval_simple_expr(expr, syms.values, dot)
            if err:
                syms.errors.append(f"line {it.line_no}: {err}")
            else:
                syms.define(name, val, it.line_no, allow_reassign=False)
            continue
        m_asg = _ASSIGN_RE.match(txt)

        if m_asg:

            name, expr = m_asg.group(1), m_asg.group(2)

            val, err = _eval_simple_expr(expr, syms.values, dot)

            if err:

                syms.errors.append(f"line {it.line_no}: {err}")

            else:

                syms.define(name, val, it.line_no, allow_reassign=True)

            continue

        kept.append(it)

    for cf in cond_stack:

        syms.errors.append(f"line {cf.line_no}: unterminated .IF block")

    return kept, syms

