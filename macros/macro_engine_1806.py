from dataclasses import dataclass
import re
from typing import Dict, List, Optional, Tuple

def _eval_rept_expr(expr: str) -> int:
    import ast, re
    s = expr.strip()
    if not s:
        raise ValueError('empty')
    try:
        return int(s, 0)
    except ValueError:
        pass
    if not re.fullmatch(r'[0-9A-Fa-fXxOoBb_+\-*/%()\s]+', s):
        raise ValueError(f'unsupported token in {s!r}')
    node = ast.parse(s, mode='eval')
    allowed = (
        ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant,
        ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod,
        ast.UAdd, ast.USub,
    )
    for sub in ast.walk(node):
        if not isinstance(sub, allowed):
            raise ValueError('disallowed AST node')
    def _eval(n):
        if isinstance(n, ast.Expression):
            return _eval(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, int) and not isinstance(n.value, bool):
            return n.value
        if isinstance(n, ast.UnaryOp):
            v = _eval(n.operand)
            return +v if isinstance(n.op, ast.UAdd) else -v
        if isinstance(n, ast.BinOp):
            a, b = _eval(n.left), _eval(n.right)
            if isinstance(n.op, ast.Add): return a + b
            if isinstance(n.op, ast.Sub): return a - b
            if isinstance(n.op, ast.Mult): return a * b
            if isinstance(n.op, ast.FloorDiv): return a // b
            if isinstance(n.op, ast.Div):
                if b == 0: raise ZeroDivisionError()
                return int(a / b)
            if isinstance(n.op, ast.Mod):
                if b == 0: raise ZeroDivisionError()
                return a % b
        raise ValueError('bad expr')
    val = _eval(node)
    if not isinstance(val, int):
        raise ValueError('non-int')
    return val


@dataclass
class MacroDef:
    name: str
    params: List[Tuple[str, Optional[str]]]  # (имя, значение_по_умолчанию)
    body: List[Tuple[int, str]]

@dataclass
class FrameItem:
    line_no: int
    text: str
    frame_id: int
    origin: str

_LABEL_RE = re.compile(r"^\s*([A-Za-zА-яЁё_@$][A-Za-zА-яЁё0-9_@$]*)\s*:(.*)$")
_IDENT_RE = re.compile(r"\b([A-Za-zА-Яа-я_][A-Za-zА-Яа-я0-9_]*)\b")

def _strip_comment(line: str) -> str:
    in_str = False
    quote = ""
    for i, ch in enumerate(line):
        if ch in ('"', "'"):
            if not in_str:
                in_str, quote = True, ch
            elif quote == ch:
                in_str = False
        elif not in_str and ch in (";",):
            return line[:i]
    return line

def _split_args(arg_str: str):
    args = []
    buf = []
    angle = 0
    paren = 0
    quote = None
    i = 0
    n = len(arg_str)
    while i < n:
        ch = arg_str[i]
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
        elif ch in ('"', "'"):
            quote = ch
            buf.append(ch)
        elif ch == "<":
            angle += 1
            if angle > 1:
                buf.append(ch)
        elif ch == ">":
            if angle > 1:
                buf.append(ch)
            angle = max(0, angle - 1)
        elif ch == "(":
            paren += 1
            buf.append(ch)
        elif ch == ")":
            paren = max(0, paren - 1)
            buf.append(ch)
        elif ch == "," and angle == 0 and paren == 0:
            args.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
        i += 1
    args.append("".join(buf).strip())
    return args

def _rename_at_at(text: str, frame_id: int) -> str:
    if "@@" not in text:
        return text
    text = re.sub(
        r"@@([A-Za-zА-Яа-я_][A-Za-zА-Яа-я0-9_]*)",
        rf"\1__F{frame_id}",
        text,
    )
    text = re.sub(r"@@(?![A-Za-zА-Яа-я0-9_])", f"L__F{frame_id}", text)
    return text


def _concat_macro_quotes(line: str, param_names) -> str:
    names = sorted({n.lstrip("\\") for n in param_names if n}, key=len, reverse=True)
    if not names:
        return line
    alt = "|".join(re.escape(n) for n in names)
    out = line
    # ??????? ??????? ???????????? ??????????: A'P -> AP, P'A -> PA, A'P'B -> APB
    out = re.sub(rf"(?<![\"'<>])'+(?=(?:{alt})\b)", "", out)
    out = re.sub(rf"(?<![A-Za-z0-9_.$])({alt})'+(?![\"'<>])", r"\1", out)
    return out


def _expand_backslash_labels(text: str, frame_id: int, param_names=()) -> str:
    names = {n.lstrip("\\").upper() for n in param_names if n}
    base_label = 30000 + int(frame_id)

    def _repl(m: re.Match) -> str:
        tok = m.group(0)
        if len(tok) > 1 and tok[1:].upper() in names:
            return tok
        return str(base_label)

    # ???????? ????????? '\' ?? ????? ?????? ????????? (? ?? ?????? ???????/???????????)
    code, sep, comment = text.partition(";")
    code = re.sub(r"\\(?![A-Za-z0-9_$]+)", _repl, code)
    return code + (sep + comment if sep else "")


def _sub_macro_params(line: str, bindings: Dict[str, str]) -> str:
    if not bindings:
        return line
    line = _concat_macro_quotes(line, bindings.keys())
    _protected = {
        "R0", "R1", "R2", "R3", "R4", "R5", "R6", "R7", "PC", "SP",
        "NOP", "HALT", "WAIT", "RTI", "BPT", "IOT", "RESET", "RTT",
        "JMP", "JSR", "RTS", "MARK", "SOB",
        "BR", "BNE", "BEQ", "BGE", "BLT", "BGT", "BLE", "BPL", "BMI",
        "BHI", "BLOS", "BVC", "BVS", "BCC", "BCS", "BHIS", "BLO",
        "MOV", "MOVB", "CMP", "CMPB", "ADD", "SUB", "BIT", "BITB",
        "BIC", "BICB", "BIS", "BISB", "XOR",
        "CLR", "CLRB", "COM", "COMB", "INC", "INCB", "DEC", "DECB",
        "NEG", "NEGB", "ADC", "ADCB", "SBC", "SBCB", "TST", "TSTB",
        "ROR", "RORB", "ROL", "ROLB", "ASR", "ASRB", "ASL", "ASLB",
        "SWAB", "SXT", "MFPS", "MTPS",
        "MACRO", "ENDM", "REPT", "ENDR", "IRP", "IRPC", "EXITM", "MEXIT", "END",
    }
    _bare_map = {
        k.lstrip("\\").upper(): v
        for k, v in bindings.items()
        if k and k.lstrip("\\").upper() not in _protected and v != ""
    }
    if _bare_map:
        _code, _sep, _cmt = line.partition(";")
        _tokens = []
        def _protect_tok(m):
            _tokens.append(m.group(0))
            return f"__MTOK_{len(_tokens)-1}__"
        _code_prot = re.sub(r'"[^"]*"|\\+\S+|\b[A-Za-z_.$][A-Za-z0-9_.$]*:', _protect_tok, _code)
        _pat = re.compile(
            r"(?<![A-Za-z0-9_.$#\\])("
            + "|".join(re.escape(k) for k in sorted(_bare_map, key=len, reverse=True))
            + r")(?![A-Za-z0-9_.$:])",
            re.I,
        )
        _code_sub = _pat.sub(lambda m: _bare_map.get(m.group(1).upper(), m.group(0)), _code_prot)
        for _i, _tok in enumerate(_tokens):
            _code_sub = _code_sub.replace(f"__MTOK_{_i}__", _tok)
        line = _code_sub + _sep + _cmt
    alt = "|".join(sorted((re.escape(k.lstrip("\\")) for k in bindings if k), key=len, reverse=True))
    if not alt:
        return line
    pat = re.compile(
        rf"\\+(?:{alt})(?![A-Za-z0-9_])|(?<![A-Za-z0-9_\\])(?:{alt})(?![A-Za-z0-9_])"
    )
    norm_bindings = {k.lstrip("\\"): v for k, v in bindings.items()}

    def _repl(match: re.Match) -> str:
        tok = match.group(0)
        stripped = tok.lstrip("\\")
        return norm_bindings.get(stripped, tok)

    return pat.sub(_repl, line)
class MacroPreprocessor:
    def __init__(self, max_depth: int = 32, max_rept: int = 200000) -> None:
        self.max_depth = max_depth
        self.max_rept = max_rept
        self.macros: Dict[str, MacroDef] = {}
        self._next_frame = 1

    def _alloc_frame(self) -> int:
        fid = self._next_frame
        self._next_frame += 1
        return fid

    def expand(self, source: str) -> Tuple[List[FrameItem], List[str]]:
        raw_lines = source.lstrip("\ufeff").splitlines()
        indexed = [(i + 1, l) for i, l in enumerate(raw_lines)]
        items, errs = self._expand_stream(indexed, depth=0, origin="root")
        # __FRAME_LOCAL_LABELS__
        scope_map = {}
        out_items = []
        lbl_def_re = re.compile(r"^(\s*)(LP\$|[1-9][0-9]?\$):(.*)$")
        lbl_ref_re = re.compile(r"(?<![A-Za-z0-9_.$])(LP\$|[1-9][0-9]?\$)(?![A-Za-z0-9_.$])")
        for it in items:
            origin = getattr(it, "origin", None)
            if origin is None and isinstance(it, dict):
                origin = it.get("origin")
            txt = getattr(it, "text", None)
            if txt is None and isinstance(it, dict):
                txt = it.get("text", str(it))
            if txt is None:
                txt = str(it)
            if origin and origin != "root":
                scope_id = re.sub(r"[^A-Za-z0-9_]", "_", str(origin))
                smap = scope_map.setdefault(origin, {})
                code, sep, comment = txt.partition(";")
                m = lbl_def_re.match(code)
                if m:
                    lead, tok, rest = m.group(1), m.group(2), m.group(3)
                    key = "LP" if tok == "LP$" else tok[:-1]
                    tag = smap.setdefault(key, f"__MF_{scope_id}_{key}")
                    code = f"{lead}{tag}:{rest}"
                def _sub(rm):
                    tok = rm.group(1)
                    key = "LP" if tok == "LP$" else tok[:-1]
                    return smap.setdefault(key, f"__MF_{scope_id}_{key}")
                code = lbl_ref_re.sub(_sub, code)
                new_txt = code + (sep + comment if sep else "")
                if hasattr(it, "text"):
                    it.text = new_txt
                elif isinstance(it, dict):
                    it["text"] = new_txt
                else:
                    it = new_txt
            out_items.append(it)
        return out_items, errs

    def _expand_stream(
        self,
        stream: List[Tuple[int, str]],
        depth: int,
        origin: str,
        bindings_stack: Optional[List[Dict[str, str]]] = None,
    ) -> Tuple[List[FrameItem], List[str]]:
        bstack: List[Dict[str, str]] = list(bindings_stack) if bindings_stack else []
        if depth > self.max_depth:
            return [], [f"line {stream[0][0] if stream else 0}: macro recursion depth exceeded"]

        out: List[FrameItem] = []
        errors: List[str] = []
        i = 0
        n = len(stream)

        while i < n:
            ln, raw = stream[i]
            clean = _strip_comment(raw).lstrip("\ufeff").strip()
            if not clean:
                i += 1
                continue

            upper = clean.upper()

            # .MACRO name arg1, arg2=def
            if upper.startswith(".MACRO"):
                rest = clean[6:].strip()
                tokens = rest.split(None, 1)
                if not tokens:
                    errors.append(f"line {ln}: .MACRO requires a name")
                    break
                mname = tokens[0].upper()
                params: List[Tuple[str, Optional[str]]] = []
                if len(tokens) > 1:
                    for p in _split_args(tokens[1]):
                        if not p:
                            continue
                        if "=" in p:
                            k, v = p.split("=", 1)
                            params.append((k.strip(), v.strip()))
                        else:
                            params.append((p.strip(), None))
                body: List[Tuple[int, str]] = []
                i += 1
                nested = 1
                while i < n and nested > 0:
                    bln, braw = stream[i]
                    bclean = _strip_comment(braw).strip().upper()
                    if bclean.startswith(".MACRO"):
                        nested += 1
                    elif bclean.startswith(".ENDM"):
                        nested -= 1
                        if nested == 0:
                            i += 1
                            break
                    body.append((bln, braw))
                    i += 1
                if nested != 0:
                    errors.append(f"line {ln}: unterminated .MACRO {mname}")
                    break
                self.macros[mname] = MacroDef(mname, params, body)
                continue

            # .REPT count
            if upper.startswith(".REPT"):
                cnt_expr = clean[5:].strip()
                try:
                    count = _eval_rept_expr(cnt_expr)
                except ValueError:
                    errors.append(f"line {ln}: invalid .REPT count '{cnt_expr}'")
                    i += 1
                    continue
                if count < 0 or count > self.max_rept:
                    errors.append(f"line {ln}: .REPT count out of range ({count})")
                    i += 1
                    continue
                body = []
                i += 1
                nested = 1
                while i < n and nested > 0:
                    bln, braw = stream[i]
                    bclean = _strip_comment(braw).strip().upper()
                    if bclean.startswith(".REPT"):
                        nested += 1
                    elif bclean.startswith(".ENDR"):
                        nested -= 1
                        if nested == 0:
                            i += 1
                            break
                    body.append((bln, braw))
                    i += 1
                if nested != 0:
                    errors.append(f"line {ln}: unterminated .REPT")
                    break
                for rep_idx in range(count):
                    fid = self._alloc_frame()
                    rep_stream = []
                    for bln, braw in body:
                        cur_l = braw
                        for _b in bstack:
                            cur_l = _sub_macro_params(cur_l, _b)
                        rep_stream.append((bln, _rename_at_at(cur_l, fid)))
                    sub_items, sub_err = self._expand_stream(
                        rep_stream, depth + 1, f"{origin}:REPT#{rep_idx}", bstack)
                    errors.extend(sub_err)
                    out.extend(sub_items)
                continue

            # Проверка вызова макроса (с опциональной меткой перед именем)
            label_prefix = ""
            stmt = clean
            m_lbl = _LABEL_RE.match(clean)
            if m_lbl:
                label_prefix = m_lbl.group(1) + ":"
                stmt = m_lbl.group(2).strip()

            stmt_parts = stmt.split(None, 1) if stmt else []
            head = stmt_parts[0].upper() if stmt_parts else ""

            # .IRP param,<item1,item2,...>
            if upper.startswith(".IRP"):
                spec = clean[4:].strip()
                if "," in spec:
                    param_name, raw_list = spec.split(",", 1)
                else:
                    param_name, raw_list = spec, ""
                param_name = param_name.strip()
                raw_list = raw_list.strip()
                if raw_list.startswith("<") and raw_list.endswith(">") and len(raw_list) >= 2:
                    raw_list = raw_list[1:-1]
                items_irp = [x.strip() for x in _split_args(raw_list)] if raw_list else []
                body = []
                i += 1
                nested = 1
                while i < len(stream):
                    bln, braw = stream[i]
                    bclean = _strip_comment(braw).strip().upper()
                    if bclean.startswith((".REPT", ".IRP", ".IRPC")):
                        nested += 1
                    elif bclean.startswith(".ENDR"):
                        nested -= 1
                        if nested == 0:
                            i += 1
                            break
                    body.append((bln, braw))
                    i += 1
                if nested != 0:
                    errors.append(f"line {ln}: unterminated .IRP")
                    break
                for rep_idx, val in enumerate(items_irp):
                    fid = self._alloc_frame()
                    bindings_irp = {param_name: val} if param_name else {}
                    rep_stream = [
                        (bln, _rename_at_at(_sub_macro_params(braw, bindings_irp), fid))
                        for bln, braw in body
                    ]
                    sub_items, sub_err = self._expand_stream(
                        rep_stream, depth + 1, f"{origin}:IRP#{rep_idx}", bstack + ([bindings_irp] if bindings_irp else []))
                    errors.extend(sub_err)
                    out.extend(sub_items)
                continue

            # .IRPC param,<string>
            if upper.startswith(".IRPC"):
                spec = clean[5:].strip()
                if "," in spec:
                    param_name, raw_chars = spec.split(",", 1)
                else:
                    param_name, raw_chars = spec, ""
                param_name = param_name.strip()
                raw_chars = raw_chars.strip()
                if raw_chars.startswith("<") and raw_chars.endswith(">") and len(raw_chars) >= 2:
                    raw_chars = raw_chars[1:-1]
                body = []
                i += 1
                nested = 1
                while i < len(stream):
                    bln, braw = stream[i]
                    bclean = _strip_comment(braw).strip().upper()
                    if bclean.startswith((".REPT", ".IRP", ".IRPC")):
                        nested += 1
                    elif bclean.startswith(".ENDR"):
                        nested -= 1
                        if nested == 0:
                            i += 1
                            break
                    body.append((bln, braw))
                    i += 1
                if nested != 0:
                    errors.append(f"line {ln}: unterminated .IRPC")
                    break
                for rep_idx, ch in enumerate(raw_chars):
                    fid = self._alloc_frame()
                    bindings_irpc = {param_name: ch} if param_name else {}
                    rep_stream = [
                        (bln, _rename_at_at(_sub_macro_params(braw, bindings_irpc), fid))
                        for bln, braw in body
                    ]
                    sub_items, sub_err = self._expand_stream(
                        rep_stream, depth + 1, f"{origin}:IRPC#{rep_idx}", bstack + ([bindings_irpc] if bindings_irpc else []))
                    errors.extend(sub_err)
                    out.extend(sub_items)
                continue

            if head in (".EXITM", ".MEXIT"):
                if depth > 0:
                    break
                errors.append(f"line {ln}: .EXITM outside macro/repeat frame")
                i += 1
                continue

            if head in self.macros:
                mdef = self.macros[head]
                args = _split_args(stmt_parts[1]) if len(stmt_parts) > 1 else []
                if len(mdef.params) > 0 and len(args) > len(mdef.params):
                    errors.append(
                        f"line {ln}: [M] macro {head} expects at most {len(mdef.params)} args, got {len(args)}"
                    )
                bindings: Dict[str, str] = {}
                for idx_p, (pname, pdef) in enumerate(mdef.params):
                    if idx_p < len(args) and args[idx_p] != "":
                        bindings[pname] = args[idx_p]
                    elif pdef is not None:
                        bindings[pname] = pdef
                    else:
                        bindings[pname] = ""

                fid = self._alloc_frame()
                macro_builtins = dict(bindings)
                macro_builtins[".NARG"] = str(len(args))
                for pname, pval in bindings.items():
                    macro_builtins[f".NCHR({pname})"] = str(len(pval.strip("<>")))
                expanded_body: List[Tuple[int, str]] = []
                for bln, braw in mdef.body:
                    line_sub = braw
                    for bkey, bval in macro_builtins.items():
                        if bkey.startswith(".NCHR("):
                            line_sub = re.sub(re.escape(bkey), bval, line_sub, flags=re.I)
                    line_sub = re.sub(r"\.NARG\b", macro_builtins[".NARG"], line_sub, flags=re.I)
                    line_sub = _sub_macro_params(line_sub, bindings)
                    line_sub = _expand_backslash_labels(line_sub, fid, bindings.keys())
                    line_sub = _rename_at_at(line_sub, fid)
                    expanded_body.append((bln, line_sub))

                if label_prefix:
                    out.append(FrameItem(ln, label_prefix, fid, origin))
                sub_items, sub_err = self._expand_stream(
                    expanded_body, depth + 1, f"{origin}:{head}#{fid}"
                )
                errors.extend(sub_err)
                out.extend(sub_items)
                i += 1
                continue

            fid = self._alloc_frame() if "@@" in clean else 0
            final_text = _rename_at_at(clean, fid) if fid else clean
            out.append(FrameItem(ln, final_text, fid, origin))
            i += 1

        return out, errors


def _split_label_prefix(line: str):
    m = _LABEL_RE.match(line)
    if not m:
        return None, line
    lbl, rest = m.group(1), m.group(2).strip()
    return (f"{lbl}:" if rest else f"{lbl}:"), rest
# _label_prefix_macro_fix
def expand_fixed_point(source: str, max_passes: int = 8):
    import re
    engine = MacroPreprocessor()
    cur_src = source
    last_items, last_errs = [], []
    macro_defs = {}

    # ????????? ???????? ????? .MACRO ... .ENDM, ????? ??? ?? ???????? ????? ?????????
    def _extract_macros(text: str):
        lines = text.splitlines()
        out, defs, depth, buf = [], [], 0, []
        for ln in lines:
            up = ln.split(";", 1)[0].strip().upper()
            if up.startswith(".MACRO"):
                depth += 1
                buf.append(ln)
                continue
            if depth > 0:
                buf.append(ln)
                if up.startswith(".ENDM"):
                    depth -= 1
                    if depth == 0:
                        defs.append("\n".join(buf))
                        buf = []
                continue
            out.append(ln)
        return defs, "\n".join(out)

    base_defs, _ = _extract_macros(source)
    for d in base_defs:
        first_ln = d.splitlines()[0].split(";", 1)[0].strip()
        parts = first_ln.split()
        if len(parts) >= 2:
            mname = parts[1].rstrip(",").upper()
            macro_defs[mname] = d

    call_re = re.compile(r"^(?:[A-Za-z0-9_.$]+:\s*)?<?([A-Za-z0-9_.$]+)(?:\s+[^<>]+)?\s*>?$")

    for _ in range(max_passes):
        items, errs = engine.expand(cur_src)
        last_items, last_errs = items, errs
        if errs:
            break

        # ???????????? ????? ???????, ??????? engine ????? ????????????????
        for k, mobj in getattr(engine, "macros", {}).items():
            uk = str(k).upper()
            if uk not in macro_defs and hasattr(mobj, "params") and hasattr(mobj, "body"):
                params = ", ".join(
                    f"{pn}={pv}" if pv is not None else pn
                    for pn, pv in mobj.params
                )
                body = "\n".join(
    item if isinstance(item, str) else (" ".join(str(x) for x in item) if isinstance(item, (tuple, list)) else str(item))
    for item in mobj.body
)
                macro_defs[uk] = f".MACRO {uk} {params}\n{body}\n.ENDM".strip()

        texts = []
        has_call = False
        for it in items:
            raw_t = getattr(it, "text", str(it))
            code, sep, comment = raw_t.partition(";")
            m_lbl = re.match(r"^(\s*)([A-Za-z0-9_.$]+:)\s*<(.*)>\s*$", code)
            if m_lbl:
                code = f"{m_lbl.group(1)}{m_lbl.group(2)}\n{m_lbl.group(3)}"
            else:
                m_ang = re.match(r"^(\s*)<(.*)>\s*$", code)
                if m_ang:
                    code = f"{m_ang.group(1)}{m_ang.group(2)}"
            t_clean = code + (sep + comment if sep else "")
            texts.append(t_clean)

            for sub_ln in code.splitlines():
                s = sub_ln.strip()
                if ":" in s and not s.lstrip().startswith("."):
                    after = s.split(":", 1)[1].strip()
                    if after:
                        s = after
                toks = s.split()
                if toks and toks[0].upper() in macro_defs:
                    has_call = True

        if not has_call:
            break

        body_src = "\n".join(texts)
        defs_prefix = "\n".join(macro_defs.values())
        next_src = (defs_prefix + "\n" + body_src) if defs_prefix else body_src
        if next_src == cur_src:
            break
        cur_src = next_src

    return last_items, last_errs
# __FIXED_POINT_EXPAND__
