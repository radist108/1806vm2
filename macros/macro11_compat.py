import re
from typing import Dict, List, Optional

_RADIX_RE = re.compile(r"\^(?:[Xx]([0-9A-Fa-f]+)|[Oo]([0-7]+)|[Dd]([0-9]+)|[Bb]([01]+))")
_LABEL_DEF_RE = re.compile(r"^([1-9][0-9]?\$|[A-Za-z_.$][A-Za-z0-9_.$]*\$?):\s*(.*)$")
_LOCAL_REF_RE = re.compile(r"(?<![A-Za-z0-9_.$])(?<!__L_)(?:([1-9][0-9]?)\$|LP\$)(?![A-Za-z0-9_.$])")


_COMP_ANGLE_RE = re.compile(r"\^C<([^<>]+)>", re.IGNORECASE)

def _eval_m11_int(expr: str) -> int:
    s = expr.strip()
    s = _RADIX_RE.sub(
        lambda mm: str(
            int(
                mm.group(2) or mm.group(3) or mm.group(4) or mm.group(5),
                16 if mm.group(2) else 8 if mm.group(3) else 10 if mm.group(4) else 2,
            )
        ),
        s,
    )
    if re.fullmatch(r"[+-]?[0-9]+", s):
        body = s.lstrip("+-")
        if len(body) > 1 and body.startswith("0"):
            sign = -1 if s.startswith("-") else 1
            return sign * int(body, 8)
        return int(s, 10)
    if re.fullmatch(r"[0-9A-Fa-fxX+\-*/() ~&|^]+", s):
        norm = re.sub(r"(?<![0-9A-Za-z_])0([0-7]+)", r"0o\1", s)
        return int(eval(norm, {"__builtins__": {}}, {})) & 0xFFFF
    raise ValueError(expr)

def normalize_complement_expr(expr: str) -> str:
    prev = None
    cur = expr
    while cur != prev:
        prev = cur
        def _csub(mm: re.Match) -> str:
            inner = mm.group(1)
            try:
                val = _eval_m11_int(inner)
                return str((~val) & 0xFFFF)
            except Exception:
                return mm.group(0)
        cur = _COMP_ANGLE_RE.sub(_csub, cur)
    return cur


def normalize_radix_expr(expr: str) -> str:
    def _sub(m: re.Match) -> str:
        if m.group(1) is not None:
            return str(int(m.group(1), 16))
        if m.group(2) is not None:
            return str(int(m.group(2), 8))
        if m.group(3) is not None:
            return str(int(m.group(3), 10))
        return str(int(m.group(4), 2))

    expr = normalize_complement_expr(expr)
    return _RADIX_RE.sub(_sub, expr)


def split_angle_args(arg_str: str) -> List[str]:
    args: List[str] = []
    buf: List[str] = []
    depth = 0
    in_str = False
    for ch in arg_str:
        if ch == '"':
            in_str = not in_str
            buf.append(ch)
        elif not in_str and ch == "<":
            depth += 1
            if depth > 1:
                buf.append(ch)
        elif not in_str and ch == ">":
            if depth > 1:
                buf.append(ch)
            depth = max(0, depth - 1)
        elif not in_str and ch == "," and depth == 0:
            args.append("".join(buf).strip())
            buf.clear()
        else:
            buf.append(ch)
    if buf or arg_str.strip():
        args.append("".join(buf).strip())
    return args


def expand_repeat_and_cond(lines: List[str]) -> List[str]:
    syms: Dict[str, int] = {}
    out: List[str] = []
    i = 0
    n = len(lines)

    def _eval_expr(expr: str) -> int:
        e = normalize_radix_expr(expr)
        for k, v in syms.items():
            e = re.sub(rf"\b{re.escape(k)}\b", str(v), e)
        return int(eval(e, {"__builtins__": {}}, {}))

    def _eval_cond(stripped: str) -> Optional[bool]:
        body = re.sub(r"^\.IF\s*", "", stripped, flags=re.IGNORECASE).strip()
        m_nb = re.match(r"^(NB|B)\s+<([^>]*)>$", body, flags=re.IGNORECASE)
        if m_nb:
            val = m_nb.group(2).strip()
            return bool(val) if m_nb.group(1).upper() == "NB" else (not bool(val))
        m_cmp = re.match(r"^(EQ|NE|LT|LE|GT|GE)\s+(.+)$", body, flags=re.IGNORECASE)
        if m_cmp:
            op = m_cmp.group(1).upper()
            try:
                val = _eval_expr(m_cmp.group(2))
            except Exception:
                return None
            return {
                "EQ": val == 0,
                "NE": val != 0,
                "LT": val < 0,
                "LE": val <= 0,
                "GT": val > 0,
                "GE": val >= 0,
            }[op]
        m_def = re.match(r"^(DEF|DF|NDF|IFNDF)\s*,?\s*([A-Za-z_.$][A-Za-z0-9_.$]*)$", body, flags=re.IGNORECASE)
        if m_def:
            kw = m_def.group(1).upper()
            sym = m_def.group(2).upper()
            defined = sym in {k.upper() for k in syms}
            return (not defined) if kw in ("NDF", "IFNDF") else defined
        return None

    while i < n:
        raw = lines[i]
        code = raw.split(";", 1)[0].strip()
        upper = code.upper()

        m_eq = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)\s*=\s*(.+)$", code)
        if m_eq and not upper.startswith("."):
            try:
                syms[m_eq.group(1)] = _eval_expr(m_eq.group(2))
            except Exception:
                pass
            out.append(raw)
            i += 1
            continue

        if upper.startswith(".REPT"):
            cnt = max(0, _eval_expr(code[5:].strip()))
            block, depth, i = [], 1, i + 1
            while i < n and depth > 0:
                u = lines[i].split(";", 1)[0].strip().upper()
                if u.startswith((".REPT", ".IRP", ".IRPC")):
                    depth += 1
                elif u.startswith((".ENDR", ".ENDM")):
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
                block.append(lines[i])
                i += 1
            for _ in range(cnt):
                out.extend(expand_repeat_and_cond(block))
            continue

        m_lbl_irp = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*:\s*)?(\.(?:IRP|IRPC)\b.*)$", code, re.IGNORECASE)
        if m_lbl_irp and m_lbl_irp.group(1):
            out.append(m_lbl_irp.group(1).strip())
            code = m_lbl_irp.group(2).strip()
            upper = code.upper()
        if upper.startswith((".IRP ", ".IRPC ")):
            is_char = upper.startswith(".IRPC ")
            rest = code[6 if is_char else 5:].strip()
            parts = split_angle_args(rest)
            param = parts[0] if parts else ""
            items_raw = parts[1].strip("<>") if len(parts) > 1 else ""
            items = list(items_raw) if is_char else split_angle_args(items_raw)
            block, depth, i = [], 1, i + 1
            while i < n and depth > 0:
                u = lines[i].split(";", 1)[0].strip().upper()
                if u.startswith((".IRP", ".IRPC", ".REPT")):
                    depth += 1
                elif u.startswith((".ENDM", ".ENDR")):
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
                block.append(lines[i])
                i += 1
            for item in items:
                sub = [
                    re.sub(rf"(?<![A-Za-z0-9_.$]){re.escape(param)}(?![A-Za-z0-9_.$])", item, bl, flags=re.IGNORECASE)
                    for bl in block
                ]
                out.extend(expand_repeat_and_cond(sub))
            continue

        if re.match(r"^\.IF\b", upper):
            active = _eval_cond(code)
            t_branch, f_branch = [], []
            in_false = False
            depth, i = 1, i + 1
            while i < n and depth > 0:
                u = lines[i].split(";", 1)[0].strip().upper()
                if re.match(r"^\.IF\b", u):
                    depth += 1
                elif u.startswith(".ENDC"):
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
                if depth == 1 and u.startswith((".IFF", ".IFT")):
                    in_false = u.startswith(".IFF")
                    i += 1
                    continue
                if depth == 1 and u.startswith(".IFTF"):
                    in_false = False
                    i += 1
                    continue
                (f_branch if in_false else t_branch).append(lines[i])
                i += 1
            if active is None:
                out.append(raw)
                out.extend(expand_repeat_and_cond(t_branch))
                if f_branch:
                    out.append('.IFF')
                    out.extend(expand_repeat_and_cond(f_branch))
                out.append('.ENDC')
                continue
            out.extend(expand_repeat_and_cond(t_branch if active else f_branch))
            continue
        out.append(raw)
        i += 1

    return out


def scope_local_labels(lines: List[str]) -> List[str]:
    out: List[str] = []
    macro_depth = 0
    block_lines: List[str] = []
    block_seq = 0

    def _flush_block(buf: List[str]) -> None:
        nonlocal block_seq
        if not buf:
            return
        gen: Dict[str, int] = {}
        seen_local: set[str] = set()
        cur_block = block_seq
        block_seq += 1

        for line in buf:
            code, sep, comment = line.partition(";")
            m_lbl = _LABEL_DEF_RE.match(code.strip())
            stripped = code
            lead = code[: len(code) - len(code.lstrip())]
            if m_lbl:
                prefixes = []
                cur_code = code.strip()
                while True:
                    m_cur = _LABEL_DEF_RE.match(cur_code)
                    if not m_cur:
                        break
                    lbl = m_cur.group(1)
                    rest = m_cur.group(2).strip()
                    if lbl == "LP$":
                        gen["LP"] = gen.get("LP", 0) + 1
                        prefixes.append(f"__L_{cur_block}_LP_{gen['LP']}:")
                    elif lbl.endswith("$") and lbl[:-1].isdigit():
                        key = lbl[:-1]
                        gen[key] = gen.get(key, 0) + 1
                        prefixes.append(f"__L_{cur_block}_{key}_{gen[key]}:")
                    else:
                        if not lbl.endswith("$"):
                            seen_local.clear()
                            cur_block = block_seq
                            block_seq += 1
                            gen.clear()
                        prefixes.append(f"{lbl}:")
                        cur_code = rest
                        break
                    cur_code = rest
                if prefixes:
                    stripped = f"{lead}{' '.join(prefixes)}" + (f" {cur_code}" if cur_code else "")

            def _ref(rm: re.Match) -> str:
                tok = rm.group(0)
                num = "LP" if tok == "LP$" else (rm.group(1) or "0")
                cur = gen.get(num, 1)
                return f"__L_{cur_block}_{num}_{cur}"

            stripped = _LOCAL_REF_RE.sub(_ref, stripped)
            out.append(stripped + (sep + comment if sep else ""))

    for line in lines:
        head = line.split(";", 1)[0].strip().upper()
        if head.startswith(".MACRO"):
            _flush_block(block_lines)
            block_lines = []
            macro_depth += 1
            out.append(line)
            continue
        if macro_depth > 0:
            out.append(line)
            if head.startswith(".ENDM"):
                macro_depth -= 1
            continue
        block_lines.append(line)

    _flush_block(block_lines)
    return out


def _replace_ascii_literals(line: str) -> str:
    # ?? ??????? ?????? ? ??????? ???????? ? ???????????
    code, sep, comment = line.partition(";")
    out = []
    i = 0
    in_quotes = False
    while i < len(code):
        ch = code[i]
        if ch == '"':
            in_quotes = not in_quotes
            out.append(ch)
            i += 1
            continue
        if not in_quotes and ch == "'" and i + 1 < len(code):
            nxt = code[i + 1]
            if nxt == "\\" and i + 2 < len(code):
                esc = {"n": 10, "r": 13, "t": 9, "\\": 92, "'": 39, '"': 34}.get(code[i + 2], ord(code[i + 2]))
                out.append(str(esc))
                i += 3
                continue
            out.append(str(ord(nxt)))
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out) + (sep + comment if sep else "")


# __UNCLOSED_REPEAT_GUARD__
def _check_unclosed_repeats(src: str):
    depth = 0
    for ln in src.splitlines():
        s = ln.split(";", 1)[0].strip().upper()
        if not s:
            continue
        if s.startswith((".REPT", ".IRP", ".IRPC")):
            depth += 1
        elif s.startswith(".ENDR"):
            depth = max(0, depth - 1)
    return depth

# __STRIP_LISTING_DIRECTIVES__
def _strip_listing_directives(text: str) -> str:
    out = []
    for line in text.splitlines():
        code = line.split(';', 1)[0].strip()
        if ':' in code:
            head, _, tail = code.partition(':')
            if '"' not in head and "'" not in head:
                code = tail.strip()
        if re.match(r'^\.(?:N?LIST)(?:\s|$)', code, re.IGNORECASE):
            out.append(f'; {line.strip()}')
            continue
        out.append(line)
    return '\n'.join(out)

def preprocess_macro11(source: str) -> str:
    source = "\n".join(_replace_ascii_literals(l) for l in source.splitlines())
    if _check_unclosed_repeats(source) > 0:
        raise ValueError("unterminated .REPT/.IRP/.IRPC block")
    lines = source.splitlines()
    lines = expand_repeat_and_cond(lines)
    lines = scope_local_labels(lines)

    # ???????? ????????? ? ?????????? ?????? (SYM = EXPR), ??????? forward-ref
    consts = {}
    for ln in lines:
        code = ln.split(";", 1)[0].strip()
        if not code or code.startswith("."):
            continue
        m = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)\s*=\s*(.+)$", code)
        if not m:
            continue
        name, expr = m.group(1), m.group(2).strip()
        try:
            expr_c = normalize_radix_expr(expr)
            expr_c = re.sub(r"\b0([0-7]+)\b", lambda mm: str(int(mm.group(1), 8)), expr_c)
            val = int(eval(expr_c, {"__builtins__": {}}, {})) & 0xFFFF
            consts[name] = str(val)
        except Exception:
            # ????????? ??? ?????????? ????? (????????, FWD_SYM = FWD_TARGET)
            consts[name] = expr

    def _resolve_alias(sym: str, depth: int = 8) -> str:
        cur = sym
        seen = set()
        for _ in range(depth):
            if cur in seen or cur not in consts:
                break
            seen.add(cur)
            nxt = consts[cur]
            if re.fullmatch(r"[A-Za-z_.$][A-Za-z0-9_.$]*", nxt):
                cur = nxt
            else:
                break
        return cur

    # ????????? <...> ?????? ?? ????? ????????????, ????? ?? ????????? ????????? ? ???????
    angle_slots = []
    def _mask_angles(text: str) -> str:
        out = []
        buf = []
        depth = 0
        for ch in text:
            if ch == "<":
                if depth == 0:
                    buf = []
                else:
                    buf.append(ch)
                depth += 1
            elif ch == ">":
                if depth > 0:
                    depth -= 1
                    if depth == 0:
                        slot = f"__M11_ANG_{len(angle_slots)}__"
                        angle_slots.append("<" + "".join(buf) + ">")
                        out.append(slot)
                    else:
                        buf.append(ch)
                else:
                    out.append(ch)
            else:
                if depth > 0:
                    buf.append(ch)
                else:
                    out.append(ch)
        if depth > 0:
            out.append("<" * depth + "".join(buf))
        return "".join(out)

    def _norm_radix_inside(s: str) -> str:
        s = normalize_radix_expr(s)
        s = re.sub(r"\^X([0-9A-Fa-f]+)", lambda m: str(int(m.group(1), 16)), s)
        s = re.sub(r"\^O([0-7]+)", lambda m: str(int(m.group(1), 8)), s)
        s = re.sub(r"\^B([01]+)", lambda m: str(int(m.group(1), 2)), s)
        return s

    def _unmask_angles(text: str) -> str:
        for _ in range(8):
            prev = text
            for i, raw_ang in enumerate(angle_slots):
                text = text.replace(f"__M11_ANG_{i}__", _norm_radix_inside(raw_ang))
            if text == prev:
                break
        return text

    norm_lines = []
    for line in lines:
        code, sep, comment = line.partition(";")
        stripped = code.strip()
        if not stripped or stripped.upper() == ".END":
            continue
        if re.match(r"^[A-Za-z_.$][A-Za-z0-9_.$]*\s*=", stripped):
            norm_lines.append(code + (sep + comment if sep else ""))
            continue

        masked_code = _mask_angles(code)
        masked_code = normalize_radix_expr(masked_code)
        str_slots = []
        def _mask_strs(s):
            def _repl(m):
                str_slots.append(m.group(0))
                return f'__M11_STR_{len(str_slots) - 1}__'
            return re.sub(r'"(?:\\.|[^"\\])*"', _repl, s)
        masked_code = _mask_strs(masked_code)

        num_consts = {k: v for k, v in consts.items() if v.isdigit()}
        if num_consts and not re.match(r"^\s*[A-Za-z_.$][A-Za-z0-9_.$]*\s*=(?!=)", masked_code):
            keys = sorted(num_consts.keys(), key=len, reverse=True)
            pat = re.compile(rf"(?<![A-Za-z0-9_.$@])(" + "|".join(re.escape(k) for k in keys) + r")(?![A-Za-z0-9_.$])")
            def _sub_const(mm):
                name = mm.group(1)
                if masked_code[mm.end():].lstrip().startswith(":"):
                    return name
                return num_consts[name]
            masked_code = pat.sub(_sub_const, masked_code)
        def _sub_indirect(mm):
            sym = mm.group(1)
            target = _resolve_alias(sym)
            return "@" + target

        masked_code = _norm_radix_inside(masked_code)
        masked_code = re.sub(r"@([A-Za-z_.$][A-Za-z0-9_.$]*)", _sub_indirect, masked_code)
        for idx, raw_str in enumerate(str_slots):
            masked_code = masked_code.replace(f'__M11_STR_{idx}__', raw_str)
        restored = _unmask_angles(masked_code)
        norm_lines.append(restored + (sep + comment if sep else ""))

    out = _strip_listing_directives("\n".join(norm_lines))
    return out
