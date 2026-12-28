import re
_MACRO_RE = re.compile(r'(?ims)^[ \t]*\.MACRO[ \t]+([A-Za-z$._][A-Za-z0-9$._]*)(?:[ \t]+([^\r\n]+))?\r?\n(.*?)^[ \t]*\.ENDM\b[^\r\n]*')
_REPT_RE = re.compile(r'(?ims)^[ \t]*\.REPT[ \t]+([^\r\n]+)\r?\n(.*?)^[ \t]*\.ENDR\b[^\r\n]*')
_IRP_RE = re.compile(r'(?ims)^[ \t]*\.IRP[ \t]+([A-Za-z$._][A-Za-z0-9$._]*)[ \t]*,[ \t]*([^\r\n]+)\r?\n(.*?)^[ \t]*(?:\.ENDM|\.ENDR)\b[^\r\n]*')
def _split_args(raw: str):
    args, cur, depth, in_q = [], [], 0, False
    for ch in raw:
        if ch == '"':
            in_q = not in_q
            cur.append(ch)
        elif not in_q and ch == '<':
            depth += 1
            cur.append(ch)
        elif not in_q and ch == '>':
            depth = max(0, depth - 1)
            cur.append(ch)
        elif not in_q and ch == ',' and depth == 0:
            args.append(''.join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if cur or raw.strip():
        args.append(''.join(cur).strip())
    return args
def _replace_bs_var(text: str, var: str, val: str) -> str:
    tok = chr(92) + var
    out = []
    i = 0
    n = len(text)
    tlen = len(tok)
    while i < n:
        if text.startswith(tok, i):
            end = i + tlen
            if end == n or not (text[end].isalnum() or text[end] == '_'):
                out.append(val)
                i = end
                continue
        out.append(text[i])
        i += 1
    return ''.join(out)
def _expand_repeats_and_macros(text: str) -> str:
    def _rept(m):
        tok = m.group(1).strip()
        try:
            cnt = int(tok, 8) if tok.isdigit() else int(tok, 0)
        except ValueError:
            return m.group(0)
        return "\n".join([m.group(2)] * max(0, cnt))
    text = _REPT_RE.sub(_rept, text)
    def _irp(m):
        var = m.group(1).strip()
        raw_list = m.group(2).strip()
        if raw_list.startswith("<") and raw_list.endswith(">"):
            raw_list = raw_list[1:-1]
        items = [x.strip() for x in raw_list.split(",") if x.strip() != ""]
        body = m.group(3)
        chunks = []
        for it in items:
            chunk = body.replace(chr(92) + var, it)
            chunk = _replace_bs_var(chunk, var, it)
            chunks.append(chunk)
        return "\n".join(chunks)
    text = _IRP_RE.sub(_irp, text)
    macros = {}
    def _collect(m):
        name = m.group(1).upper()
        params = [
                (x.partition("=")[0].strip().lstrip("\\").upper(), x.partition("=")[2].strip() if "=" in x else None)
                for x in (m.group(2) or "").split(",") if x.strip()
            ]
        macros[name] = (params, m.group(3))
        return ""
    text = _MACRO_RE.sub(_collect, text)
    if not macros:
        return text
    def _expand_once(cur_text: str):
        changed = False
        out_lines = []
        for ln in cur_text.splitlines():
            s = ln.strip()
            if not s or s.startswith(";"):
                out_lines.append(ln)
                continue
            m_call = re.match(
                r"^(?:([A-Za-z$._][A-Za-z0-9$._]*):[ \t]*)?([A-Za-z$._][A-Za-z0-9$._]*)(?:[ \t]+([^\r\n;]+))?(.*)$",
                ln,
            )
            if m_call:
                lbl, mn, raw_args, tail = m_call.groups()
                mn_u = mn.upper()
                if mn_u in macros:
                    params, body = macros[mn_u]
                    args = _split_args(raw_args or "")
                    narg = len([a for a in args if a != ""])
                    expanded = body
                    for i, param_name in enumerate(params):
                        val = args[i] if i < len(args) else ""
                        val_inner = val[1:-1] if (len(val) >= 2 and val.startswith("<") and val.endswith(">")) else val
                        expanded = expanded.replace(chr(92) + param_name, val_inner)
                        expanded = expanded.replace(chr(92) + param_name.lower(), val_inner)
                    for _i, _p in enumerate(params):
                        _v = args[_i] if _i < len(args) else ""
                        _vi = _v[1:-1] if (len(_v) >= 2 and _v.startswith("<") and _v.endswith(">")) else _v
                        if _p and _vi:
                            expanded = re.sub(r"(?<!\\)\b" + re.escape(_p) + r"\b", _vi, expanded, flags=re.IGNORECASE)
                    expanded = re.sub(r"(?i)\.NARG\b", str(narg), expanded)
                    expanded = re.sub(
                        r"(?i)\.NCHR[ \t]+([^,\r\n;]+)",
                        lambda mm: str(len(mm.group(1).strip().strip("<>"))),
                        expanded,
                    )
                    if lbl:
                        out_lines.append(f"{lbl}:")
                    out_lines.append(expanded)
                    if tail and tail.strip():
                        out_lines.append(tail.strip())
                    changed = True
                    continue
            out_lines.append(ln)
        return "\n".join(out_lines), changed

    cur = text
    for _ in range(4):
        cur, changed = _expand_once(cur)
        if not changed:
            break
    return cur
def _eval_shifts(line: str) -> str:
    if "<<" not in line and ">>" not in line:
        return line
    def _parse_num(tok: str) -> int:
        tok = tok.strip()
        try:
            return int(tok, 8)
        except ValueError:
            return int(tok, 10)
    def _l(m):
        val = (_parse_num(m.group(1)) << _parse_num(m.group(2))) & 0o177777
        return oct(val)[2:] or "0"
    def _r(m):
        val = (_parse_num(m.group(1)) >> _parse_num(m.group(2))) & 0o177777
        return oct(val)[2:] or "0"
    cur = line
    for _ in range(4):
        nxt = re.sub(r"\b([0-9]+)[ \t]*<<[ \t]*([0-9]+)\b", _l, cur)
        nxt = re.sub(r"\b([0-9]+)[ \t]*>>[ \t]*([0-9]+)\b", _r, nxt)
        if nxt == cur:
            break
        cur = nxt
    return cur
def _t58_fix_byte_strings(text: str) -> str:
    out = []
    for ln in text.splitlines():
        m = re.match(r'^(\s*)\.BYTE\s+"([^"]*)"(.*)$', ln, re.IGNORECASE)
        if m:
            indent, s_txt, tail = m.groups()
            bs = [oct(b)[2:] if b else '0' for b in s_txt.encode('latin-1', errors='replace')]
            for b in bs:
                out.append(f'{indent}.BYTE {b}')
            if tail and tail.strip().startswith(';'):
                out.append(f'{indent}{tail.strip()}')
            continue
        out.append(ln)
    return '\n'.join(out)
def _t58_split_multi_byte(text: str) -> str:
    out = []
    for ln in text.splitlines():
        m = re.match(r'^([ \t]*(?:[A-Za-z$._][A-Za-z0-9$._]*:[ \t]*)?)\.BYTE[ \t]+([^;\r\n]+)(.*)$', ln, re.IGNORECASE)
        if m:
            prefix, ops_raw, tail = m.groups()
            if '"' not in ops_raw and ',' in ops_raw:
                ops = [x.strip() for x in ops_raw.split(',') if x.strip()]
                if len(ops) > 1:
                    lbl_m = re.match(r'^([ \t]*)([A-Za-z$._][A-Za-z0-9$._]*:)[ \t]*$', prefix)
                    if lbl_m:
                        indent, lbl = lbl_m.groups()
                        out.append(f'{indent}{lbl}')
                        b_indent = indent + '    '
                    else:
                        b_indent = prefix
                    for i, op in enumerate(ops):
                        suffix = f' {tail.strip()}' if (i == len(ops) - 1 and tail and tail.strip().startswith(';')) else ''
                        out.append(f'{b_indent}.BYTE {op}{suffix}')
                    continue
        out.append(ln)
    return '\n'.join(out)
def _t58_fix_ascii(text: str) -> str:
    out = []
    q = chr(34)
    for ln in text.splitlines():
        m = re.match(r'^([ \t]*(?:[A-Za-z$._][A-Za-z0-9$._]*:[ \t]*)?)\.(ASCIIZ|ASCII)[ \t]+' + q + r'([^' + q + r']*)' + q + r'(.*)$', ln, re.IGNORECASE)
        if m:
            prefix, kind, txt_s, tail = m.groups()
            lbl_m = re.match(r'^([ \t]*)([A-Za-z$._][A-Za-z0-9$._]*:)[ \t]*$', prefix)
            if lbl_m:
                indent, lbl = lbl_m.groups()
                out.append(f'{indent}{lbl}')
                b_indent = indent + '    '
            else:
                b_indent = prefix if prefix.strip() == '' else prefix + '    '
            bs_list = [oct(b)[2:] if b else '0' for b in txt_s.encode('latin-1', errors='replace')]
            if kind.upper() == 'ASCIIZ':
                bs_list.append('0')
            if not bs_list:
                bs_list = ['0']
            for b in bs_list:
                out.append(f'{b_indent}.BYTE {b}')
            if tail and tail.strip().startswith(';'):
                out.append(f'{b_indent}{tail.strip()}')
            continue
        out.append(ln)
    return '\n'.join(out)


def _t58_norm_bang_expr(text: str) -> str:
    out = []
    for ln in text.splitlines():
        if "!" not in ln:
            out.append(ln)
            continue
        buf = []
        in_q = False
        i = 0
        while i < len(ln):
            ch = ln[i]
            if ch == '"':
                in_q = not in_q
                buf.append(ch)
                i += 1
                continue
            if not in_q and ch == ";":
                buf.append(ln[i:])
                break
            if not in_q and ch == "!":
                prev = "".join(buf).rstrip()
                if prev and re.search(r"[A-Za-z0-9_$.>)]$", prev):
                    buf.append(" | ")
                    i += 1
                    continue
                m = re.match(r"\s*([0-9]+)", ln[i + 1:])
                if m:
                    val = int(m.group(1), 8)
                    buf.append("1" if val == 0 else "0")
                    i += 1 + m.end()
                    continue
                buf.append("0")
                i += 1
                continue
            buf.append(ch)
            i += 1
        out.append("".join(buf))
    return "\n".join(out)


def preprocess_source(source: str) -> str:
    if not source:
        return source
    source = _t58_norm_bang_expr(source)
    text = _expand_repeats_and_macros(source)
    out = []
    set_vars = {}
    cur_addr = None
    for ln in text.splitlines():
        up = ln.strip().upper()
        if up.startswith('.TITLE') or up.startswith('.SBTTL'):
            out.append('; ' + ln)
            continue
        m_org = re.match(r'^(\s*)ORG\s+(.+)$', ln, re.IGNORECASE)
        if m_org:
            indent, raw_addr = m_org.groups()
            addr_s = raw_addr.strip()
            try:
                addr_v = int(addr_s, 8)
                if cur_addr is not None and addr_v < cur_addr:
                    out.append(f'{indent}; ORG_BACKWARD {addr_s}')
                    continue
                cur_addr = addr_v
            except ValueError:
                pass
            out.append(f'{indent}. = {addr_s}')
            continue
        m_set = re.match(r'^(\s*)([A-Za-z$._][A-Za-z0-9$._]*)\s+\.(?:SET|ASSIGN)\s+(.+)$', ln, re.IGNORECASE)
        if m_set:
            sym = m_set.group(2).upper()
            expr = m_set.group(3).strip()
            for k, v in set_vars.items():
                expr = re.sub(r'\b' + re.escape(k) + r'\b', str(v), expr)
            try:
                val = int(expr, 8)
            except Exception:
                val = expr
            set_vars[sym] = val
            out.append('; ' + ln)
            continue
        if set_vars and not up.startswith(';') and not re.match(r'^\s*[A-Za-z$._][A-Za-z0-9$._]*\s*=', ln):
            for k, v in set_vars.items():
                ln = re.sub(r'\b' + re.escape(k) + r'\b', str(v), ln)
        m_asz = re.match(r'^(\s*)\.(ASCIIZ|ASCII)\s+"([^"]*)"(\s*(?:;.*)?)?$', ln, re.IGNORECASE)
        if m_asz:
            indent, kind, txt, tail = m_asz.groups()
            tail = tail or ''
            bs_list = [oct(b)[2:] if b else '0' for b in txt.encode('latin-1', errors='replace')]
            if kind.upper() == 'ASCIIZ':
                bs_list.append('0')
            if not bs_list:
                bs_list = ['0']
            for b in bs_list:
                out.append(f'{indent}.BYTE {b}')
            if tail.strip():
                out.append(f'{indent}{tail.strip()}')
            continue
        m_bstr = re.match(r'^(\s*)\.BYTE\s+"([^"]*)"(\s*(?:;.*)?)?$', ln, re.IGNORECASE)
        if m_bstr:
            indent, txt, tail = m_bstr.groups()
            bs_list = [oct(b)[2:] if b else '0' for b in txt.encode('latin-1', errors='replace')]
            for b in bs_list:
                out.append(f'{indent}.BYTE {b}')
            continue
        ln = re.sub(r'@\((R[0-7]|SP|PC)\)', r'(\1)', ln, flags=re.IGNORECASE)
        ln = _eval_shifts(ln)
        out.append(ln)
    text = '\n'.join(out)
    for _ in range(4):
        text = re.sub(r'<([^<>\r\n]+)>', r'(\1)', text)
    text = re.sub(r'(\d+)\s*!\s*0\b', r'\1', text)
    text = _t58_fix_ascii(text)
    text = _t58_fix_byte_strings(text)
    text = _t58_split_multi_byte(text)
    return text
