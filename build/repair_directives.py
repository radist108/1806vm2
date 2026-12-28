import hashlib
import json
import pathlib
import re

root = pathlib.Path(r"C:\1806VM2")
p = root / "macros" / "directives_1806.py"
lines = p.read_text(encoding="utf-8").splitlines()

# Находим строку вызова _ex(
ex_idx = next((i for i, l in enumerate(lines) if "_ex(" in l and "def _ex" not in l), None)
assert ex_idx is not None, "_ex call not found"

# Проверяем, есть ли return после _ex
tail_has_return = any("return " in l for l in lines[ex_idx:])
print("ex_idx:", ex_idx + 1, "tail_has_return:", tail_has_return)

if not tail_has_return:
    # Убираем случайный голый 'return out' на верхнем уровне после _expand_macros
    cleaned = []
    for i, l in enumerate(lines):
        if i > ex_idx and l.strip() == "return out":
            continue
        cleaned.append(l)
    cleaned.append('    return (None, err) if err else ("\\n".join(ex), None)')
    p.write_text("\n".join(cleaned) + "\n", encoding="utf-8")
    print("appended return tuple")

mp = root / "build" / "release_manifest_sha256.json"
m = json.loads(mp.read_text(encoding="utf-8"))
files = m.get("files", m) if isinstance(m, dict) else m
key = "macros\\directives_1806.py"
digest = hashlib.sha256(p.read_bytes()).hexdigest()
cur = files.get(key)
files[key] = dict(cur, sha256=digest) if isinstance(cur, dict) else {"sha256": digest}
mp.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("manifest:", digest)
