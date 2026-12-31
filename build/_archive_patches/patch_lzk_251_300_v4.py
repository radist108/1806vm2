import ast
import hashlib
import json
import pathlib
import shutil

root = pathlib.Path(r"C:\1806VM2")
p = root / "core" / "pipeline_1806.py"
bak = root / "build" / "pipeline_1806.py.bak"
if bak.exists():
    shutil.copy2(bak, p)

raw = p.read_bytes()
had_crlf = b"\r\n" in raw
src = raw.decode("utf-8").replace("\r\n", "\n")

marker = "# === LZK_251_300_CORE_PATCH ==="
helper_lines = [
    "",
    marker,
    "def _lzk_expand_macros_and_equ(source: str):",
    "    import re",
    "    bs = chr(92)",
    "    errs = []",
    "    lines = source.splitlines()",
    "    macros = {}",
    "    macro_seq = 0",
    "    local_seq = 0",
    "",
    "    def _eval_rept_count(expr: str) -> int:",
    "        expr = expr.strip()",
    "        if not expr:",
    "            return 0",
    "        if re.fullmatch(r'[0-9]+', expr):",
    "            return int(expr, 8) if expr.startswith('0') and len(expr) > 1 else int(expr, 10)",
    "        try:",
    "            return max(0, int(eval(expr, {'__builtins__': {}}, {})))",
    "        except Exception:",
    "            return 0",
    "",
    "    def _subst_macro_body(body, params, args, seq, lseq):",
    "        out_lines = []",
    "        for raw_b in body:",
    "            el = raw_b",
    "            for i_p, pname in enumerate(params):",
    "                pval = args[i_p] if i_p < len(args) and args[i_p] != '' else '0'",
    "                el = re.sub(bs + bs + re.escape(pname) + r\"'?\", pval, el, flags=re.I)",
    "                el = re.sub(r\"'\" + re.escape(pname), pval, el, flags=re.I)",
    "                el = el.replace(bs + bs + str(i_p + 1), pval)",
    "                el = el.replace(bs + str(i_p + 1), pval)",
    "            el = re.sub(bs + bs + r'[1-9]', '0', el)",
    "            el = el.replace(bs + bs + '?', str(seq)).replace(bs + '?', str(seq))",
    "            el = re.sub(r'^(\\s*)(\\d+)\\$(\\s*:)', lambda m: m.group(1) + f'L_{lseq}_' + m.group(2) + ':', el)",
    "            el = re.sub(r'\\b(\\d+)\\$', lambda m: f'L_{lseq}_' + m.group(1), el)",
    "            out_lines.append(el)",
    "        return out_lines",
    "",
    "    def _expand_lines(block, depth=0):",
    "        nonlocal macro_seq, local_seq",
    "        if depth > 12:",
    "            return block",
    "        res = []",
    "        idx = 0",
    "        while idx < len(block):",
    "            raw_l = block[idx]",
    "            code_l = raw_l.split(';', 1)[0].rstrip()",
    "            s = code_l.strip()",
    "            m_def = re.match(r'^\\.MACRO\\s+([A-Za-z_.$][A-Za-z0-9_.$]*)(?:\\s+(.*))?$', s, re.I)",
    "            if m_def:",
    "                mname = m_def.group(1).upper()",
    "                params = [x.strip().upper() for x in (m_def.group(2) or '').split(',') if x.strip()]",
    "                mbody = []",
    "                idx += 1",
    "                mdepth = 1",
    "                while idx < len(block) and mdepth > 0:",
    "                    bs_l = block[idx].split(';', 1)[0].strip().upper()",
    "                    if re.match(r'^\\.MACRO\\b', bs_l): mdepth += 1",
    "                    elif re.match(r'^\\.ENDM\\b', bs_l):",
    "                        mdepth -= 1",
    "                        if mdepth == 0:",
    "                            idx += 1",
    "                            break",
    "                    if mdepth > 0: mbody.append(block[idx])",
    "                    idx += 1",
    "                macros[mname] = (params, mbody)",
    "                continue",
    "            m_rept = re.match(r'^\\.REPT\\s+(.+)$', s, re.I)",
    "            if m_rept:",
    "                cnt = _eval_rept_count(m_rept.group(1))",
    "                rbody = []",
    "                idx += 1",
    "                rdepth = 1",
    "                while idx < len(block) and rdepth > 0:",
    "                    bs_l = block[idx].split(';', 1)[0].strip().upper()",
    "                    if re.match(r'^\\.REPT\\b', bs_l): rdepth += 1",
    "                    elif re.match(r'^\\.ENDR\\b', bs_l):",
    "                        rdepth -= 1",
    "                        if rdepth == 0:",
    "                            idx += 1",
    "                            break",
    "                    if rdepth > 0: rbody.append(block[idx])",
    "                    idx += 1",
    "                exp_rbody = _expand_lines(rbody, depth + 1)",
    "                for _ in range(cnt): res.extend(exp_rbody)",
    "                continue",
    "            m_dir = re.match(r'^(?:[A-Za-z0-9_.$]+:?\\s+)?\\.(WORD|BYTE)\\b(.*)$', s, re.I)",
    "            if m_dir and not m_dir.group(2).strip():",
    "                errs.append(f'line {idx + 1}: [E] empty .{m_dir.group(1).upper()} operand list')",
    "            m_equ = re.match(r'^([A-Za-z_.$][A-Za-z0-9_.$]*)\\s+\\.EQU\\s+(.+)$', s, re.I)",
    "            if m_equ:",
    "                res.append(f'{m_equ.group(1).upper()} = {m_equ.group(2).strip()}')",
    "                idx += 1",
    "                continue",
    "            m_call = re.match(r'^(?:([A-Za-z_.$][A-Za-z0-9_.$]*):\\s+)?([A-Za-z_.$][A-Za-z0-9_.$]*)(?:\\s+(.*))?$', s, re.I)",
    "            if m_call and m_call.group(2).upper() in macros:",
    "                lbl, mname, arg_str = m_call.group(1), m_call.group(2).upper(), m_call.group(3) or ''",
    "                params, mbody = macros[mname]",
    "                args = [a.strip() for a in arg_str.split(',')] if arg_str.strip() else []",
    "                macro_seq += 1",
    "                local_seq += 1",
    "                subst = ([f'{lbl}:'] if lbl else []) + _subst_macro_body(mbody, params, args, macro_seq, local_seq)",
    "                res.extend(_expand_lines(subst, depth + 1))",
    "                idx += 1",
    "                continue",
    "            res.append(raw_l)",
    "            idx += 1",
    "        return res",
    "",
    "    expanded = _expand_lines(lines, 0)",
    "    sep = chr(10)",
    "    return sep.join(expanded), errs",
    "",
]
helper = "\n".join(helper_lines)

if marker in src:
    src = src[: src.index(marker)]

candidate = src + helper
tree = ast.parse(candidate)
fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_assemble_v2_core"), None)
assert fn is not None, "_assemble_v2_core AST node not found"

lines = candidate.splitlines(keepends=True)
hook_lines = [
    "    _pre_src, _pre_errs = _lzk_expand_macros_and_equ(source)\n",
    "    if _pre_errs:\n",
    "        return False, 'ASSEMBLE: FAIL' + chr(10) + chr(10).join(_pre_errs), {}\n",
    "    source = _pre_src\n",
]
if "_lzk_expand_macros_and_equ(source)" not in candidate:
    first_stmt = fn.body[0]
    lines[first_stmt.lineno - 1 : first_stmt.lineno - 1] = hook_lines
    candidate = "".join(lines)

ast.parse(candidate)
p.write_text(candidate.replace("\n", "\r\n") if had_crlf else candidate, encoding="utf-8", newline="")

mp = root / "build" / "release_manifest_sha256.json"
m = json.loads(mp.read_text(encoding="utf-8"))
files = m.get("files", m) if isinstance(m, dict) else m
key = "core\\pipeline_1806.py"
digest = hashlib.sha256(p.read_bytes()).hexdigest()
cur = files.get(key)
files[key] = dict(cur, sha256=digest) if isinstance(cur, dict) else {"sha256": digest}
mp.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("PATCH_251_300_V4_OK", digest)
