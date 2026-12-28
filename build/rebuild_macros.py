import hashlib
import json
import pathlib
import re

root = pathlib.Path(r"C:\1806VM2")
p = root / "macros" / "directives_1806.py"
src = p.read_text(encoding="utf-8")

# Вырезаем блок def _expand_macros(...): ... до ex, err = _ex(
m_start = re.search(r"^[ \t]*def _expand_macros\(lines\):[ \t]*\r?\n", src, flags=re.M)
m_ex = re.search(r"^[ \t]*ex,\s*err\s*=\s*_ex\(", src, flags=re.M)
assert m_start and m_ex, "markers not found"

helper = '''
def _expand_macros(lines):
    macros = {}
    out = []
    i = 0
    while i < len(lines):
        raw = lines[i]
        code = raw.split(";", 1)[0].strip()
        m = re.match(r"^(?:[A-Za-z0-9_$.]+:\\s*)?\\.MACRO\\s+([A-Za-z0-9_.$]+)(?:\\s+(.*))?$", code, re.I)
        if m:
            name = m.group(1).upper()
            params = [x.strip() for x in (m.group(2) or "").split(",") if x.strip()]
            body = []
            i += 1
            while i < len(lines):
                c2 = lines[i].split(";", 1)[0].strip()
                if re.match(r"^(?:[A-Za-z0-9_$.]+:\\s*)?\\.ENDM\\b", c2, re.I):
                    break
                body.append(lines[i])
                i += 1
            macros[name] = (params, body)
            i += 1
            continue
        parts = re.split(r"[\\s,]+", code, maxsplit=1)
        head = parts[0].upper() if parts else ""
        if head in macros:
            params, body = macros[head]
            tail_s = parts[1].strip() if len(parts) > 1 else ""
            args = [x.strip() for x in tail_s.split(",") if x.strip()] if tail_s else []
            for ln in body:
                c_ln = ln.split(";", 1)[0].strip()
                if re.match(r"^(?:[A-Za-z0-9_$.]+:\\s*)?\\.MEXIT\\b", c_ln, re.I):
                    break
                exp = ln
                for idx, val in enumerate(args, 1):
                    exp = re.sub(r"#" + str(idx) + r"\\b", val, exp)
                for p_name, val in zip(params, args):
                    exp = re.sub(r"\\b" + re.escape(p_name) + r"\\b", val, exp)
                out.append(exp)
            i += 1
            continue
        out.append(raw)
        i += 1
    return out
'''

# Находим def expand_directives( чтобы вставить _expand_macros перед ней
m_fn = re.search(r"^def expand_directives\(", src, flags=re.M)
assert m_fn, "expand_directives not found"

prefix = src[:m_start.start()]
middle = src[m_ex.start():]
# Убираем старый хвост после ex, err = _ex(...), если он был битым
middle = re.sub(
    r"^[ \t]*ex,\s*err\s*=\s*_ex\([^\n]*\)\s*\r?\n(?:[ \t]*return[^\n]*\r?\n?)*",
    '    ex, err = _ex(_expand_macros(source_text.splitlines()), 0)\n    return (None, err) if err else ("\\n".join(ex), None)\n',
    middle,
    count=1,
    flags=re.M,
)

# Пересобираем файл: helper перед expand_directives
before_fn = prefix[:m_fn.start()]
from_fn = prefix[m_fn.start():]
new_src = before_fn + helper.lstrip("\n") + "\n" + from_fn + middle
p.write_text(new_src, encoding="utf-8")
print("rebuilt macros/directives_1806.py")

mp = root / "build" / "release_manifest_sha256.json"
m = json.loads(mp.read_text(encoding="utf-8"))
files = m.get("files", m) if isinstance(m, dict) else m
key = "macros\\directives_1806.py"
digest = hashlib.sha256(p.read_bytes()).hexdigest()
cur = files.get(key)
files[key] = dict(cur, sha256=digest) if isinstance(cur, dict) else {"sha256": digest}
mp.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("manifest:", digest)
