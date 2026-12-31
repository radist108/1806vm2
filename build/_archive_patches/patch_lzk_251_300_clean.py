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
    "    while i < len(lines):\n"
    "        raw_l = lines[i]\n"
    "        code_l = raw_l.split(';', 1)[0].rstrip()\n"
    "        m_def = re.match(r'^\\s*\\.MACRO\\s+([A-Za-z_.$][A-Za-z0-9_.$]*)(?:\\s+(.*))?$', code_l, re.I)\n"
    "        if m_def:\n"
    "            mname = m_def.group(1).upper()\n"
    "            params = [x.strip().upper() for x in (m_def.group(2) or '').split(',') if x.strip()]\n"
    "            body: list[str] = []\n"
    "            i += 1\n"
    "            depth = 1\n"
    "            while i < len(lines) and depth > 0:\n"
    "                bl = lines[i].split(';', 1)[0].strip().upper()\n"
    "                if re.match(r'^\\.MACRO\\b', bl): depth += 1\n"
    "                elif re.match(r'^\\.ENDM\\b', bl):\n"
    "                    depth -= 1\n"
    "                    if depth == 0:\n"
    "                        i += 1\n"
    "                        break\n"
    "                if depth > 0:\n"
    "                    body.append(lines[i])\n"
    "                i += 1\n"
    "            macros[mname] = (params, body)\n"
    "            continue\n"
    "\n"
    "        m_dir = re.match(r'^(?:[A-Za-z0-9_.$]+:?\\s+)?\\.(WORD|BYTE)\\b(.*)$', code_l.strip(), re.I)\n"
    "        if m_dir and not m_dir.group(2).strip():\n"
    "            errs.append(f'line {i+1}: [E] empty .{m_dir.group(1).upper()} operand list')\n"
    "\n"
    "        m_equ = re.match(r'^([A-Za-z_.$][A-Za-z0-9_.$]*)\\s+\\.EQU\\s+(.+)$', code_l.strip(), re.I)\n"
    "        if m_equ:\n"
    "            sym = m_equ.group(1).upper()\n"
    "            val = m_equ.group(2).strip()\n"
    "            equs[sym] = val\n"
    "            out.append(f'{sym} = {val}')\n"
    "            i += 1\n"
    "            continue\n"
    "\n"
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
    "                    for _ in range(max(0, cnt)):\n"
    "                        rep_out.extend(rbody)\n"
    "                else:\n"
    "                    rep_out.append(expanded[j])\n"
    "                    j += 1\n"
    "            lines[i+1:i+1] = rep_out\n"
    "            i += 1\n"
    "            continue\n"
    "\n"
    "        out.append(raw_l)\n"
    "        i += 1\n"
    "    return '\\n'.join(out), errs\n"
)

if marker not in src:
    src = src + helper

target = "def _assemble_v2_core("
pos = src.find(target)
assert pos != -1, "_assemble_v2_core not found"
sig_end = src.find("):", pos)
assert sig_end != -1, "signature end not found"
line_after_sig = src.find("\n", sig_end) + 1

rest = src[line_after_sig:]
insert_at = line_after_sig
for q in ('"""', "'''"):
    stripped = rest.lstrip(" ")
    if stripped.startswith(q):
        q_start = line_after_sig + (len(rest) - len(stripped))
        q_end = src.find(q, q_start + 3)
        if q_end != -1:
            insert_at = src.find("\n", q_end) + 1
        break

hook = (
    "    _pre_src, _pre_errs = _lzk_expand_macros_and_equ(source)\n"
    "    if _pre_errs:\n"
    "        return False, 'ASSEMBLE: FAIL\\n' + '\\n'.join(_pre_errs), {}\n"
    "    source = _pre_src\n"
)
if "_lzk_expand_macros_and_equ(source)" not in src[pos:pos + 2000]:
    src = src[:insert_at] + hook + src[insert_at:]

p.write_text(src.replace("\n", "\r\n") if had_crlf else src, encoding="utf-8", newline="")

mp = root / "build" / "release_manifest_sha256.json"
m = json.loads(mp.read_text(encoding="utf-8"))
files = m.get("files", m) if isinstance(m, dict) else m
key = "core\\pipeline_1806.py"
digest = hashlib.sha256(p.read_bytes()).hexdigest()
cur = files.get(key)
files[key] = dict(cur, sha256=digest) if isinstance(cur, dict) else {"sha256": digest}
mp.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("PATCH_CLEAN_OK", digest)
