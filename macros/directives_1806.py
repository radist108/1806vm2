import re
_L = r"^(?:[A-Za-z0-9_$.]+:\s*)?"
_OR = re.compile(_L + r"\.(?:REPT|IRP|IRPC)\b", re.I)
_CR = re.compile(_L + r"\.ENDR\b", re.I)
_OI = re.compile(_L + r"\.IF(?:N?DEF)?\b", re.I)
_CI = re.compile(_L + r"\.ENDC\b", re.I)
_EL = re.compile(_L + r"\.ELSE\b", re.I)
def _end(lines, s, o, c):
    d = 1
    for i in range(s, len(lines)):
        t = lines[i].split(";", 1)[0].strip()
        if o.match(t): d += 1
        elif c.match(t):
            d -= 1
            if d == 0: return i
    return -1
def _int(e):
    s = e.strip()
    return int(s, 8) if re.match(r"^[+-]?0[0-7]+$", s) else int(s, 0)
def _sub(line, p, v):
    if not p:
        return line
    out = re.sub(r'(?<!\\)\\{1,2}' + re.escape(p) + r'(?![A-Za-z0-9_$.])', lambda _: v, line)
    if re.match(r'^\s*[A-Za-z0-9_$.]+:\s*$', out):
        return out
    return re.sub(r'(?<![A-Za-z0-9_$.\\])' + re.escape(p) + r'(?![A-Za-z0-9_$.])', lambda _: v, out)
def _subst_macro_line(line: str, params, args) -> str:
    exp = line
    for idx, val in enumerate(args, 1):
        exp = re.sub(r"#" + str(idx) + r"\b", lambda _m, _v=val: _v, exp)
        exp = re.sub(r"(?<!\\)\\" + str(idx) + r"(?![0-9])", lambda _m, _v=val: _v, exp)
    for idx_p, p_entry in enumerate(params):
        p_name, p_def = p_entry if isinstance(p_entry, tuple) else (p_entry, "")
        if not p_name:
            continue
        val = args[idx_p] if idx_p < len(args) and args[idx_p] != "" else p_def
        exp = _sub(exp, p_name, val)
    exp = re.sub(r"(?<!\\)\\(?=\s*(?:,|;|$))", "", exp)
    return exp

def _split_macro_args(raw: str):
    args, cur, depth, in_q = [], [], 0, False
    for ch in raw:
        if ch == '"':
            in_q = not in_q
            cur.append(ch)
        elif not in_q and ch == "<":
            depth += 1
            cur.append(ch)
        elif not in_q and ch == ">":
            depth = max(0, depth - 1)
            cur.append(ch)
        elif not in_q and ch == "," and depth == 0:
            args.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if cur or raw.strip():
        args.append("".join(cur).strip())
    cleaned = []
    for a in args:
        if len(a) >= 2 and a.startswith("<") and a.endswith(">"):
            cleaned.append(a[1:-1].strip())
        else:
            cleaned.append(a)
    return cleaned

def _expand_macros(lines):
    macros = {}
    out = []
    i = 0
    irp_depth = 0
    irp_macro_depth = 0
    macro_def_re = re.compile(r"^(?:[A-Za-z0-9_$.]+:\s*)?\.MACRO\s+([A-Za-z0-9_.$]+)(?:[\s,]+(.*))?$", re.I)
    endm_re = re.compile(r"^(?:[A-Za-z0-9_$.]+:\s*)?\.ENDM\b", re.I)
    mexit_re = re.compile(r"^(?:[A-Za-z0-9_$.]+:\s*)?\.MEXIT\b", re.I)
    listing_dir_re = re.compile(r"^(?:[A-Za-z0-9_$.]+:\s*)?\.(?:PAGE|TITLE|SBTTL|LIST|NLIST)\b", re.I)
    irp_open_re = re.compile(r"^(?:[A-Za-z0-9_$.]+:\s*)?\.IRP[C]?\b", re.I)
    rept_open_re = re.compile(r"^(?:[A-Za-z0-9_$.]+:\s*)?\.REPT\b", re.I)
    endr_re = re.compile(r"^(?:[A-Za-z0-9_$.]+:\s*)?\.ENDR\b", re.I)

    while i < len(lines):
        raw = lines[i]
        code = raw.split(";", 1)[0].strip()
        if not code:
            out.append(raw)
            i += 1
            continue

        if irp_depth > 0:
            if macro_def_re.match(code):
                irp_macro_depth += 1
            elif endm_re.match(code):
                if irp_macro_depth > 0:
                    irp_macro_depth -= 1
                else:
                    irp_depth -= 1
            elif irp_macro_depth == 0 and (irp_open_re.match(code) or rept_open_re.match(code)):
                irp_depth += 1
            elif irp_macro_depth == 0 and endr_re.match(code):
                irp_depth = max(0, irp_depth - 1)
            out.append(raw)
            i += 1
            continue
        if irp_open_re.match(code):
            irp_depth = 1
            irp_macro_depth = 0
            out.append(raw)
            i += 1
            continue
        m = macro_def_re.match(code)
        if m:
            name = m.group(1).upper()
            raw_params = (m.group(2) or "").strip()
            params = []
            for x in (_split_macro_args(raw_params) if raw_params else []):
                if "=" in x:
                    pname, pdef = x.split("=", 1)
                    params.append((pname.strip(), pdef.strip()))
                else:
                    params.append((x.strip(), ""))
            body = []
            i += 1
            while i < len(lines):
                c2 = lines[i].split(";", 1)[0].strip()
                if endm_re.match(c2):
                    break
                body.append(lines[i])
                i += 1
            if name in macros:
                return None, f"line {i+1}: [E] duplicate macro {name}"
            macros[name] = (params, body)
            i += 1
            continue

        if endm_re.match(code):
            if irp_depth > 0:
                irp_depth -= 1
                out.append(raw)
                i += 1
                continue
            return None, f"line {i+1}: [E] unexpected .ENDM"

        if listing_dir_re.match(code):
            i += 1
            continue

        # Поддержка вызова с меткой: "START: M" или "M arg1, arg2"
        label_prefix = ""
        rest = code
        m_lbl = re.match(r"^([A-Za-z0-9_$.]+:)\s*(.*)$", code)
        if m_lbl and not m_lbl.group(1).startswith("."):
            cand = m_lbl.group(2).strip().split()[0].upper() if m_lbl.group(2).strip() else ""
            if cand in macros:
                label_prefix = m_lbl.group(1) + " "
                rest = m_lbl.group(2).strip()

        parts = re.split(r"[\s,]+", rest, maxsplit=1)
        head = parts[0].upper() if parts else ""
        if head in macros:
            params, body = macros[head]
            tail_s = parts[1].strip() if len(parts) > 1 else ""
            args = _split_macro_args(tail_s) if tail_s else []
            if len(args) > len(params):
                return None, f"line {i+1}: [E] too many arguments for macro {head}"
            first_emitted = False
            for ln in body:
                c_ln = ln.split(";", 1)[0].strip()
                if mexit_re.match(c_ln):
                    break
                exp = _subst_macro_line(ln, params, args)
                if label_prefix and not first_emitted:
                    exp = label_prefix + exp.lstrip()
                    first_emitted = True
                out.append(exp)
            i += 1
            continue

        out.append(raw)
        i += 1

    if not macros:
        return out, None

    def _expand_once(cur_lines):
        nxt = []
        changed = False
        idx_l = 0
        while idx_l < len(cur_lines):
            ln_raw = cur_lines[idx_l]
            c_l = ln_raw.split(";", 1)[0].strip()
            lbl_p = ""
            rest_l = c_l
            m_l = re.match(r"^([A-Za-z0-9_$.]+:)\s*(.*)$", c_l)
            if m_l and not m_l.group(1).startswith("."):
                cand_l = m_l.group(2).strip().split()[0].upper() if m_l.group(2).strip() else ""
                if cand_l in macros:
                    lbl_p = m_l.group(1) + " "
                    rest_l = m_l.group(2).strip()
            parts_l = re.split(r"[\s,]+", rest_l, maxsplit=1)
            head_l = parts_l[0].upper() if parts_l else ""
            if head_l in macros:
                changed = True
                prms, bdy = macros[head_l]
                t_s = parts_l[1].strip() if len(parts_l) > 1 else ""
                a_list = _split_macro_args(t_s) if t_s else []
                first_e = False
                for bln in bdy:
                    if mexit_re.match(bln.split(";", 1)[0].strip()):
                        break
                    exp_l = _subst_macro_line(bln, prms, a_list)
                    if lbl_p and not first_e:
                        exp_l = lbl_p + exp_l.lstrip()
                        first_e = True
                    nxt.append(exp_l)
            else:
                nxt.append(ln_raw)
            idx_l += 1
        return nxt, changed

    cur = out
    for _ in range(8):
        cur, did = _expand_once(cur)
        if not did:
            break
    return cur, None



def _end_irp(lines, start, open_re):
    depth = 1
    macro_depth = 0
    for j in range(start, len(lines)):
        c = lines[j].split(";", 1)[0].strip()
        if re.match(r"^(?:[A-Za-z0-9_$.]+:\s*)?\.MACRO\b", c, re.I):
            macro_depth += 1
            continue
        if re.match(r"^(?:[A-Za-z0-9_$.]+:\s*)?\.ENDM\b", c, re.I):
            if macro_depth > 0:
                macro_depth -= 1
                continue
            depth -= 1
            if depth == 0:
                return j
            continue
        if macro_depth == 0:
            if open_re.match(c):
                depth += 1
            elif _CR.match(c):
                depth -= 1
                if depth == 0:
                    return j
    return -1

def expand_directives(source_text, max_rept=200000, max_depth=16):
    if not source_text: return source_text, None
    def _ex(lines, d):
        if d > max_depth: return None, "nesting depth exceeded"
        syms = set()
        for ln in lines:
            c = ln.split(";", 1)[0].strip()
            m = re.match(r"^([A-Za-z0-9_$.]+)\s*=\s*[^=]|\ .EQU\s+([A-Za-z0-9_$.]+)".replace(" ", ""), c, re.I)
            if m: syms.add((m.group(1) or m.group(2)).upper())
        out, i = [], 0
        while i < len(lines):
            raw = lines[i]; code = raw.split(";", 1)[0].strip()
            if _CR.match(code): return None, f"line {i+1}: [E] .ENDR without .REPT"
            m = re.match(_L + r"\.REPT\s+(.+)$", code, re.I)
            if m:
                ei = _end(lines, i+1, _OR, _CR)
                if ei == -1: return None, f"line {i+1}: [E] unterminated .REPT"
                try: cnt = _int(m.group(1))
                except Exception: return None, f"line {i+1}: [E] invalid .REPT count"
                if cnt < 0 or cnt > max_rept: return None, f"line {i+1}: [E] invalid .REPT count {cnt}"
                body = lines[i+1:ei]
                for _ in range(cnt):
                    eb, err = _ex(body, d+1)
                    if err: return None, err
                    out.extend(eb)
                i = ei + 1; continue
            m = re.match(_L + r"\.IRP\s+([A-Za-z0-9_.$]+)\s*,\s*(.+)$", code, re.I)
            if m:
                ei = _end_irp(lines, i+1, _OR)
                if ei == -1: return None, f"line {i+1}: [E] unterminated .IRP"
                p, a = m.group(1), m.group(2).strip()
                if a.startswith("<") and a.endswith(">"):
                    inner = a[1:-1].strip(); items = [x.strip() for x in inner.split(",")] if inner else []
                else: items = [x.strip() for x in a.split(",") if x.strip()]
                body = lines[i+1:ei]
                _lbl_m = re.match(r"^([A-Za-z0-9_$.]+:)\s*", code)
                if _lbl_m:
                    out.append(_lbl_m.group(1))
                for v in items:
                    eb, err = _ex([_sub(b, p, v) for b in body], d+1)
                    if err: return None, err
                    out.extend(eb)
                i = ei + 1; continue
            m = re.match(_L + r"\.IRPC\s+([A-Za-z0-9_.$]+)\s*,\s*(.+)$", code, re.I)
            if m:
                ei = _end_irp(lines, i+1, _OR)
                if ei == -1: return None, f"line {i+1}: [E] unterminated .IRPC"
                p, txt = m.group(1), m.group(2).strip()
                if (txt.startswith('"') and txt.endswith('"')) or (txt.startswith("<") and txt.endswith(">")): txt = txt[1:-1]
                body = lines[i+1:ei]; hb = any(re.search(r"\.BYTE\b", b, re.I) for b in body)
                for ch in txt:
                    eb, err = _ex([_sub(b, p, str(ord(ch)) if hb else ch) for b in body], d+1)
                    if err: return None, err
                    out.extend(eb)
                i = ei + 1; continue
            m = re.match(_L + r"\.(IFDEF|IFNDEF|IF)\s+(.+)$", code, re.I)
            if m:
                k, arg = m.group(1).upper(), m.group(2).strip()
                ei = _end(lines, i+1, _OI, _CI)
                if ei == -1: return None, f"line {i+1}: [E] unterminated .{k}"
                eli, dc = -1, 1
                for j in range(i+1, ei):
                    c2 = lines[j].split(";", 1)[0].strip()
                    if _OI.match(c2): dc += 1
                    elif _CI.match(c2): dc -= 1
                    elif dc == 1 and _EL.match(c2): eli = j; break
                if k == "IFDEF": cond = arg.upper() in syms
                elif k == "IFNDEF": cond = arg.upper() not in syms
                else:
                    try:
                        cond = _int(arg) != 0
                    except Exception:
                        if re.match(r"^[A-Za-z_.$][A-Za-z0-9_.$]*$", arg):
                            labels = {
                                m_lbl.group(1).upper()
                                for ln_s in lines
                                for m_lbl in [re.match(r"^\s*([A-Za-z_.$][A-Za-z0-9_.$]*)\s*:", ln_s.split(";", 1)[0])]
                                if m_lbl
                            }
                            if arg.upper() not in syms and arg.upper() not in labels:
                                return None, f"line {i+1}: [E] undefined symbol in .IF: {arg}"
                        cond = False
                br = lines[i+1:eli] if (cond and eli != -1) else (lines[i+1:ei] if cond else (lines[eli+1:ei] if eli != -1 else []))
                eb, err = _ex(br, d+1)
                if err: return None, err
                out.extend(eb)
                i = ei + 1; continue
            out.append(raw); i += 1
        return out, None
    _m_lines, _m_err = _expand_macros(source_text.splitlines())
    if _m_err:
        return None, _m_err
    ex, err = _ex(_m_lines, 0)
    return (None, err) if err else ("\n".join(ex), None)
