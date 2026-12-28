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
helper = r'''
# === LZK_251_300_CORE_PATCH ===
def _lzk_expand_macros_and_equ(source: str) -> tuple[str, list[str]]:
    import re

    errs: list[str] = []
    lines = source.splitlines()
    macros: dict[str, tuple[list[str], list[str]]] = {}
    equs: dict[str, str] = {}
    out: list[str] = []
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

    def _normalize_data_literals(line: str) -> str:
        m = re.match(r"^(\s*(?:[A-Za-z0-9_.$]+:\s+)?\.(?:WORD|BYTE)\s+)(.+?)(\s*;.*)?$", line, re.I)
        if not m:
            return line
        prefix, body, comment = m.group(1), m.group(2), m.group(3) or ""
        parts = [x.strip() for x in body.split(",")]
        fixed: list[str] = []
        for tok in parts:
            # Переводим десятичные литералы с 8/9 или >=100 в .BYTE в восьмеричный вид для ядра, если нет явного префикса
            m_num = re.fullmatch(r"([+-]?)(\d+)", tok)
            if m_num:
                sign, digits = m_num.group(1), m_num.group(2)
                if any(c in "89" for c in digits) or (m.group(1).upper().find(".BYTE") != -1 and int(digits, 10) >= 64):
                    val = int(digits, 10)
                    if sign == "-":
                        val = (-val) & 0xFF
                    fixed.append(f"{val:o}")
                    continue
            fixed.append(tok)
        return prefix + ", ".join(fixed) + comment

    def _expand_lines(block: list[str], depth: int = 0) -> list[str]:
        nonlocal macro_seq, local_seq
        if depth > 8:
            return block
        res: list[str] = []
        idx = 0
        while idx < len(block):
            raw_l = block[idx]
            stripped_comment = raw_l.split(";", 1)[0].rstrip()
            s = stripped_comment.strip()

            m_def = re.match(r"^\.MACRO\s+([A-Za-z_.$][A-Za-z0-9_.$]*)(?:\s+(.*))?$", s, re.I)
            if m_def:
                mname = m_def.group(1).upper()
                params = [x.strip().upper() for x in (m_def.group(2) or "").split(",") if x.strip()]
                mbody: list[str] = []
                idx += 1
                mdepth = 1
                while idx < len(block) and mdepth > 0:
                    bs = block[idx].split(";", 1)[0].strip().upper()
                    if re.match(r"^\.MACRO\b", bs):
                        mdepth += 1
                    elif re.match(r"^\.ENDM\b", bs):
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
                    bs = block[idx].split(";", 1)[0].strip().upper()
                    if re.match(r"^\.REPT\b", bs):
                        rdepth += 1
                    elif re.match(r"^\.ENDR\b", bs):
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
                equs[sym] = val
                res.append(f"{sym} = {val}")
                idx += 1
                continue

            # Вызов макроса (с учётом опциональной метки перед именем)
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
                for b_line in mbody:
                    el = b_line
                    # Конкатенация вида L\A: или L'A:
                    for i_p, pname in enumerate(params):
                        pval = args[i_p] if i_p < len(args) and args[i_p] != "" else "0"
                        el = re.sub(r"\\" + re.escape(pname) + r"'?", pval, el, flags=re.I)
                        el = re.sub(r"'" + re.escape(pname), pval, el, flags=re.I)
                        el = el.replace("\\" + str(i_p + 1), pval)
                    el = re.sub(r"\\[1-9]", "0", el)
                    el = el.replace("\\?", str(macro_seq))
                    el = re.sub(r"\b(\d+)\$", rf"L{local_seq}_\1", el)
                    subst.append(el)
                res.extend(_expand_lines(subst, depth + 1))
                idx += 1
                continue

            # Нормализация меток: без ':' перед мнемоникой и с точкой (L.1: -> L_1:)
            norm_l = raw_l
            norm_l = re.sub(r"^([A-Za-z_][A-Za-z0-9_]*)\.([A-Za-z0-9_]+):", r"\1_\2:", norm_l)
            norm_l = re.sub(r"^([A-Za-z_][A-Za-z0-9_.$]*)\s+(NOP|HALT|BR|MOV|ADD|SUB|CLR|INC|DEC|JMP|JSR|RTS)\b", r"\1:\2", norm_l)
            norm_l = _normalize_data_literals(norm_l)
            res.append(norm_l)
            idx += 1
        return res

    out = _expand_lines(lines, 0)
    return "\n".join(out), errs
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
print("PATCH_251_300_V2_OK", digest)
