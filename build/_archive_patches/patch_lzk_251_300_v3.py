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
helper = '''
# === LZK_251_300_CORE_PATCH ===
def _lzk_expand_macros_and_equ(source: str) -> tuple[str, list[str]]:
    import re

    bs = chr(92)
    errs: list[str] = []
    lines = source.splitlines()
    macros: dict[str, tuple[list[str], list[str]]] = {}
    macro_seq = 0
    local_seq = 0

    def _eval_rept_count(expr: str) -> int:
        expr = expr.strip()
        if not expr:
            return 0
        if re.fullmatch(r"[0-9]+", expr):
            return int(expr, 8) if expr.startswith("0") and len(expr) > 1 else int(expr, 10)
        try:
            val = int(eval(expr, {"__builtins__": {}}, {}))
            return max(0, val)
        except Exception:
            return 0

    def _subst_macro_body(body: list[str], params: list[str], args: list[str], seq: int, lseq: int) -> list[str]:
        out_lines: list[str] = []
        for raw_b in body:
            el = raw_b
            for i_p, pname in enumerate(params):
                pval = args[i_p] if i_p < len(args) and args[i_p] != "" else "0"
                el = re.sub(bs + bs + re.escape(pname) + r"'?", pval, el, flags=re.I)
                el = re.sub(r"'" + re.escape(pname), pval, el, flags=re.I)
                el = el.replace(bs + bs + str(i_p + 1), pval)
                el = el.replace(bs + str(i_p + 1), pval)
            el = re.sub(bs + bs + r"[1-9]", "0", el)
            el = el.replace(bs + bs + "?", str(seq)).replace(bs + "?", str(seq))
            el = re.sub(r"^(\s*)(\d+)\$(\s*:)", rf"\1L_{lseq}_\2:", el)
            el = re.sub(r"\b(\d+)\$", rf"L_{lseq}_\1", el)
            out_lines.append(el)
        return out_lines

    def _expand_lines(block: list[str], depth: int = 0) -> list[str]:
        nonlocal macro_seq, local_seq
        if depth > 12:
            return block
        res: list[str] = []
        idx = 0
        while idx < len(block):
            raw_l = block[idx]
            code_l = raw_l.split(";", 1)[0].rstrip()
            s = code_l.strip()

            m_def = re.match(r"^\.MACRO\s+([A-Za-z_.$][A-Za-z0-9_.$]*)(?:\s+(.*))?$", s, re.I)
            if m_def:
                mname = m_def.group(1).upper()
                params = [x.strip().upper() for x in (m_def.group(2) or "").split(",") if x.strip()]
                mbody: list[str] = []
                idx += 1
                mdepth = 1
                while idx < len(block) and mdepth > 0:
                    bs_l = block[idx].split(";", 1)[0].strip().upper()
                    if re.match(r"^\.MACRO\b", bs_l):
                        mdepth += 1
                    elif re.match(r"^\.ENDM\b", bs_l):
                        mdepth -= 1
                        if mdepth == 0:
                            idx += 1
                            break
                    if mdepth > 0:
                        mbody.append(block[idx])
                    idx += 1
                macros[mname] = (params, mbody)
                continue

            m_rept = re.match(r"^\.REPT\s+(.+)$", s, re.I)
            if m_rept:
                cnt = _eval_rept_count(m_rept.group(1))
                rbody: list[str] = []
                idx += 1
                rdepth = 1
                while idx < len(block) and rdepth > 0:
                    bs_l = block[idx].split(";", 1)[0].strip().upper()
                    if re.match(r"^\.REPT\b", bs_l):
                        rdepth += 1
                    elif re.match(r"^\.ENDR\b", bs_l):
                        rdepth -= 1
                        if rdepth == 0:
                            idx += 1
                            break
                    if rdepth > 0:
                        rbody.append(block[idx])
                    idx += 1
                expanded_rbody = _expand_lines(rbody, depth + 1)
                for _ in range(cnt):
                    res.extend(expanded_rbody)
                continue

            m_dir = re.match(r"^(?:[A-Za-z0-9_.$]+:\s+)?\.(WORD|BYTE)\b(.*)$", s, re.I)
            if m_dir and not m_dir.group(2).strip():
                errs.append(f"line {idx + 1}: [E] empty .{m_dir.group(1).upper()} operand list")

            m_equ = re.match(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)\s+\.EQU\s+(.+)$", s, re.I)
            if m_equ:
                sym = m_equ.group(1).upper()
                val = m_equ.group(2).strip()
                res.append(f"{sym} = {val}")
                idx += 1
                continue

            m_call = re.match(r"^(?:([A-Za-z_.$][A-Za-z0-9_.$]*):\s+)?([A-Za-z_.$][A-Za-z0-9_.$]*)(?:\s+(.*))?$", s, re.I)
            if m_call and m_call.group(2).upper() in macros:
                lbl, mname, arg_str = m_call.group(1), m_call.group(2).upper(), m_call.group(3) or ""
                params, mbody = macros[mname]
                args = [a.strip() for a in arg_str.split(",")] if arg_str.strip() else []
                macro_seq += 1
                local_seq += 1
                subst: list[str] = []
                if lbl:
                    subst.append(f"{lbl}:")
                subst.extend(_subst_macro_body(mbody, params, args, macro_seq, local_seq))
                res.extend(_expand_lines(subst, depth + 1))
                idx += 1
                continue

            res.append(raw_l)
            idx += 1
        return res

    expanded = _expand_lines(lines, 0)
    return "\n".join(expanded), errs
'''

if marker in src:
    src = src[: src.index(marker)]

tree = ast.parse(src + helper)
fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_assemble_v2_core"), None)
assert fn is not None, "_assemble_v2_core AST node not found"

src = src + helper
lines = src.splitlines(keepends=True)
hook = (
    "    _pre_src, _pre_errs = _lzk_expand_macros_and_equ(source)\n"
    "    if _pre_errs:\n"
    "        return False, 'ASSEMBLE: FAIL\\n' + '\\n'.join(_pre_errs), {}\n"
    "    source = _pre_src\n"
)
if "_lzk_expand_macros_and_equ(source)" not in src:
    first_stmt = fn.body[0]
    lines.insert(first_stmt.lineno - 1, hook)
    src = "".join(lines)

ast.parse(src)
p.write_text(src.replace("\n", "\r\n") if had_crlf else src, encoding="utf-8", newline="")

mp = root / "build" / "release_manifest_sha256.json"
m = json.loads(mp.read_text(encoding="utf-8"))
files = m.get("files", m) if isinstance(m, dict) else m
key = "core\\pipeline_1806.py"
digest = hashlib.sha256(p.read_bytes()).hexdigest()
cur = files.get(key)
files[key] = dict(cur, sha256=digest) if isinstance(cur, dict) else {"sha256": digest}
mp.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("PATCH_251_300_V3_FIXED_OK", digest)
