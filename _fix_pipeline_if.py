import ast
import os
import pathlib
import shutil
import tempfile

root = pathlib.Path(r"C:\1806VM2")
dst = root / r"core\pipeline_1806.py"
bak_dir = root / ".backups"

# Ищем последний валидный бэкап pipeline_1806.py
valid_bak = None
if bak_dir.exists():
    for b in sorted(bak_dir.glob("pipeline_*"), reverse=True):
        cand = b / "pipeline_1806.py"
        if cand.exists():
            try:
                ast.parse(cand.read_text(encoding="utf-8-sig"))
                valid_bak = cand
                break
            except SyntaxError:
                continue

assert valid_bak is not None, "No valid pipeline_1806.py backup found"
shutil.copy2(valid_bak, dst)

text = dst.read_text(encoding="utf-8-sig")
lines = text.splitlines(keepends=True)

# Добавляем хелпер на уровне модуля (если ещё нет)
helper_marker = "def _pipeline_unclosed_if_depth("
if helper_marker not in text:
    helper_code = (
        "\ndef _pipeline_unclosed_if_depth(src_text: str) -> int:\n"
        "    if not isinstance(src_text, str) or not src_text:\n"
        "        return 0\n"
        "    bal = 0\n"
        "    in_macro = False\n"
        "    for ln in src_text.splitlines():\n"
        "        up = ln.split(';', 1)[0].strip().upper()\n"
        "        if not up:\n"
        "            continue\n"
        "        op = up.split()[0].rstrip(':')\n"
        "        if op in ('.MACRO', '.REPT', '.IRP', '.IRPC'):\n"
        "            in_macro = True\n"
        "            continue\n"
        "        if op in ('.ENDM', '.ENDR'):\n"
        "            in_macro = False\n"
        "            continue\n"
        "        if in_macro:\n"
        "            continue\n"
        "        if op.startswith(('.IF', '.IFDEF', '.IFNDEF', '.IFDF', '.IFNDF', '.IFEQ', '.IFNE')):\n"
        "            bal += 1\n"
        "        elif op == '.ENDC':\n"
        "            bal -= 1\n"
        "    return bal\n"
    )
    fn_idx = next(i for i, l in enumerate(lines) if l.startswith("def assemble_v2("))
    lines.insert(fn_idx, helper_code)

# Вставляем проверку перед возвратом ASSEMBLE: OK внутри assemble_v2
out = []
in_v2 = False
for l in lines:
    if l.startswith("def assemble_v2("):
        in_v2 = True
    elif in_v2 and l.startswith("def ") and not l.startswith("def assemble_v2("):
        in_v2 = False

    if in_v2 and "return True," in l and "_pipeline_unclosed_if_depth" not in "".join(out[-6:]):
        ind = l[: len(l) - len(l.lstrip())]
        out.append(
            f"{ind}_if_src_v2 = locals().get('source') or locals().get('src') or locals().get('text') or ''\n"
            f"{ind}_if_d_v2 = _pipeline_unclosed_if_depth(_if_src_v2)\n"
            f"{ind}if _if_d_v2 > 0 and not getattr(locals().get('res'), 'words', None):\n"
            f"{ind}    return False, f'ASSEMBLE: FAIL\\nunterminated .IF block (depth={{_if_d_v2}})', {{}}\n"
        )
    out.append(l)

new_text = "".join(out)
ast.parse(new_text)

dst.parent.mkdir(parents=True, exist_ok=True)
fd, tmp_name = tempfile.mkstemp(prefix=".pipe_", suffix=".py", dir=str(dst.parent))
os.close(fd)
tmp_path = pathlib.Path(tmp_name)
tmp_path.write_text(new_text, encoding="utf-8")
os.replace(tmp_path, dst)
print("OK_RESTORED_FROM:", valid_bak)
print("OK_UPDATED:", dst)
