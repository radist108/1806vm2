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

# Перезапускаем чистый патчер из apply_lzk_251_300 с переносом hook после docstring _assemble_v2_core
marker = "# === LZK_251_300_CORE_PATCH ==="
if marker not in src:
    helper_path = root / "build" / "apply_lzk_251_300.py"
    helper_txt = helper_path.read_text(encoding="utf-8")
    m_start = helper_txt.find('helper = (')
    m_end = helper_txt.find('\n    src = src + helper')
    assert m_start != -1 and m_end != -1
    ns: dict = {}
    exec(helper_txt[m_start:m_end], ns)
    src = src + ns["helper"]

target = "def _assemble_v2_core("
pos = src.find(target)
assert pos != -1
sig_end = src.find("):", pos)
assert sig_end != -1
line_after_sig = src.find("\n", sig_end) + 1

# Пропускаем docstring, если он есть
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
if "_lzk_expand_macros_and_equ(source)" not in src[pos:pos+1500]:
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
print("HOOK_FIXED_OK", digest)
