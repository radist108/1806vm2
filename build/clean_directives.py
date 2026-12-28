import hashlib
import json
import pathlib

root = pathlib.Path(r"C:\1806VM2")
p = root / "macros" / "directives_1806.py"
lines = p.read_text(encoding="utf-8").splitlines()

# Находим строку вызова _ex( внутри expand_directives
ex_call = next(i for i, l in enumerate(lines) if "ex, err = _ex(" in l)
print("ex_call line:", ex_call + 1)

# Удаляем все return out / return out, None, попавшие в тело expand_directives между строкой 94 и ex_call
cleaned = []
for i, l in enumerate(lines):
    s = l.strip()
    if 90 <= i <= ex_call and s in ("return out", "return out, None"):
        print("drop stray return at line:", i + 1, l)
        continue
    cleaned.append(l)

# Убеждаемся, что после ex_call нет лишнего return out
final = []
for i, l in enumerate(cleaned):
    if i > ex_call and l.strip() == "return out":
        print("drop trailing return out at line:", i + 1)
        continue
    final.append(l)

# Если последняя строка не кортеж (None, err) / ("\n".join(ex), None) — фиксируем её
if not any("return (None, err)" in l for l in final[-3:]):
    final.append('    return (None, err) if err else ("\\n".join(ex), None)')

p.write_text("\n".join(final) + "\n", encoding="utf-8")
print("wrote macros/directives_1806.py, lines:", len(final))

mp = root / "build" / "release_manifest_sha256.json"
m = json.loads(mp.read_text(encoding="utf-8"))
files = m.get("files", m) if isinstance(m, dict) else m
key = "macros\\directives_1806.py"
digest = hashlib.sha256(p.read_bytes()).hexdigest()
cur = files.get(key)
files[key] = dict(cur, sha256=digest) if isinstance(cur, dict) else {"sha256": digest}
mp.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("manifest updated:", digest)
