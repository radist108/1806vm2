import hashlib
import json
import pathlib
import re
import shutil

root = pathlib.Path(r"C:\1806VM2")
p = root / "core" / "pipeline_1806.py"
bak = root / "build" / "pipeline_1806.py.bak"
if not bak.exists():
    shutil.copy2(p, bak)

raw = p.read_bytes()
had_crlf = b"\r\n" in raw
src = raw.decode("utf-8").replace("\r\n", "\n")

marker = "# === LZK_251_300_CORE_PATCH ==="
if marker not in src:
    helper = (
        f"\n{marker}\n"
        "def _lzk_expand_macros_and_equ(source: str) -> tuple[str, list[str]]:\n"
        "    errs: list[str] = []\n"
        "    lines = source.splitlines()\n"
        "    macros: dict[str, tuple[list[str], list[str]]] = {}\n"
        "    equs: dict[str, str] = {}\n"
        "    out: list[str] = []\n"
        "    i = 0\n"
        "    macro_seq = 0\n"
        "    rdepth = 0\n"
        "    rdef_line = 0\n"
        "    while i < len(lines):\n"
        "        raw_l = lines[i]\n"
        "        code_l = raw_l.split(';', 1)[0].rstrip()\n"
        "        m_def = re.match(r'^\\s*\\.MACRO\\s+([A-Za-z_.$][A-Za-z0-9_.$]*)(?:\\s+(.*))?$', code_l, re.I)\n"
        "        if m_def:\n"
        "            mname = m_def.group(1).upper()\n"
        "            params = [x.strip().upper() for x in (m_def.group(2) or '').split(',') if x.strip()]\n"
        "            def_line = i + 1\n"
        "            body: list[str] = []\n"
        "            i += 1\n"
        "            mdepth = 1\n"
        "            while i < len(lines) and mdepth > 0:\n"
        "                bl = lines[i].split(';', 1)[0].strip().upper()\n"
        "                if re.match(r'^\\.MACRO\\b', bl): mdepth += 1\n"
        "                elif re.match(r'^\\.ENDM\\b', bl):\n"
        "                    mdepth -= 1\n"
        "                    if mdepth == 0:\n"
        "                        i += 1\n"
        "                        break\n"
        "                if mdepth > 0:\n"
        "                    body.append(lines[i])\n"
        "                i += 1\n"
        "            if mdepth > 0:\n"
        "                errs.append(f'line {def_line}: [E] unterminated .MACRO {mname}')\n"
        "            macros[mname] = (params, body)\n"
        "            continue\n"
        "        if re.match(r'^\\.ENDM\\b', code_l.strip(), re.I):\n"
        "            errs.append(f'line {i+1}: [E] unexpected .ENDM outside .MACRO')\n"
        "            i += 1\n"
        "            continue\n"
        "        if re.match(r'^\\.REPT\\b', code_l.strip(), re.I):\n"
        "            if rdepth == 0:\n"
        "                rdef_line = i + 1\n"
        "            rdepth += 1\n"
        "        elif re.match(r'^\\.ENDR\\b', code_l.strip(), re.I):\n"
        "            if rdepth == 0:\n"
        "                errs.append(f'line {i+1}: [E] unexpected .ENDR outside .REPT')\n"
        "                i += 1\n"
        "                continue\n"
        "            rdepth -= 1\n"
        "        m_dir = re.match(r'^(?:[A-Za-z0-9_.$]+:?\\s+)?\\.(WORD|BYTE)\\b(.*)$', code_l.strip(), re.I)\n"
        "        if m_dir and not m_dir.group(2).strip():\n"
        "            errs.append(f'line {i+1}: [E] empty .{m_dir.group(1).upper()} operand list')\n"
        "        m_equ = re.match(r'^([A-Za-z_.$][A-Za-z0-9_.$]*)\\s+\\.EQU\\s+(.+)$', code_l.strip(), re.I)\n"
        "        if m_equ:\n"
        "            sym = m_equ.group(1).upper()\n"
        "            val = m_equ.group(2).strip()\n"
        "            equs[sym] = val\n"
        "            out.append(f'{sym} = {val}')\n"
        "            i += 1\n"
        "            continue\n"
        "        parts = code_l.strip().split(None, 1)\n"
        "        if parts and parts[0].upper() in macros:\n"
        "            mname = parts[0].upper()\n"
        "            params, body = macros[mname]\n"
        "            args = [a.strip() for a in (parts[1].split(',') if len(parts) > 1 and parts[1].strip() else [])]\n"
        "            macro_seq += 1\n"
        "            expanded: list[str] = []\n"
        "            for b_line in body:\n"
        "                el = b_line\n"
        "                el = re.sub(r'\\\\\\?', str(macro_seq), el)\n"
        "                for idx_p, pname in enumerate(params):\n"
        "                    pval = args[idx_p] if idx_p < len(args) else '0'\n"
        "                    el = re.sub(r'\\\\' + re.escape(pname) + r'\\b', pval, el, flags=re.I)\n"
        "                    el = el.replace('\\\\' + str(idx_p + 1), pval)\n"
        "                el = re.sub(r'\\\\[1-9]', '0', el)\n"
        "                expanded.append(el)\n"
        "            rep_out: list[str] = []\n"
        "            j = 0\n"
        "            while j < len(expanded):\n"
        "                m_rep = re.match(r'^\\s*\\.REPT\\s+(.+)$', expanded[j].split(';', 1)[0].strip(), re.I)\n"
        "                if m_rep:\n"
        "                    try:\n"
        "                        cnt = int(eval(m_rep.group(1), {'__builtins__': {}}))\n"
        "                    except Exception:\n"
        "                        cnt = 0\n"
        "                    rbody: list[str] = []\n"
        "                    j += 1\n"
        "                    while j < len(expanded) and not re.match(r'^\\s*\\.ENDR\\b', expanded[j].strip(), re.I):\n"
        "                        rbody.append(expanded[j])\n"
        "                        j += 1\n"
        "                    if j < len(expanded):\n"
        "                        j += 1\n"
        "                    else:\n"
        "                        errs.append(f'line {i+1}: [E] unterminated .REPT')\n"
        "                    for _ in range(max(0, cnt)):\n"
        "                        rep_out.extend(rbody)\n"
        "                else:\n"
        "                    rep_out.append(expanded[j])\n"
        "                    j += 1\n"
        "            lines[i+1:i+1] = rep_out\n"
        "            i += 1\n"
        "            continue\n"
        "        out.append(raw_l)\n"
        "        i += 1\n"
        "    if rdepth > 0:\n"
        "        errs.append(f'line {rdef_line or len(lines)}: [E] unterminated .REPT')\n"
        "    return '\\n'.join(out), errs\n"
    )
    src = src + helper

    # Подключаем проверку пустых .WORD/.BYTE и макросов в начале _assemble_v2_core
    target = "def _assemble_v2_core("
    pos = src.find(target)
    if pos != -1:
        body_start = src.find("\n", pos)
        if body_start != -1:
            hook = (
                "\n    _pre_src, _pre_errs = _lzk_expand_macros_and_equ(source)\n"
                "    if _pre_errs:\n"
                "        return False, 'ASSEMBLE: FAIL\\n' + '\\n'.join(_pre_errs), {}\n"
                "    source = _pre_src\n"
            )
            if "_lzk_expand_macros_and_equ(source)" not in src[pos:pos+600]:
                src = src[:body_start] + hook + src[body_start:]

p.write_text(src.replace("\n", "\r\n") if had_crlf else src, encoding="utf-8", newline="")

mp = root / "build" / "release_manifest_sha256.json"
m = json.loads(mp.read_text(encoding="utf-8"))
files = m.get("files", m) if isinstance(m, dict) else m
key = "core\\pipeline_1806.py"
digest = hashlib.sha256(p.read_bytes()).hexdigest()
cur = files.get(key)
files[key] = dict(cur, sha256=digest) if isinstance(cur, dict) else {"sha256": digest}
mp.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("PATCH_251_300_OK", digest)
