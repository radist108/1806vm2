import datetime, pathlib, shutil, sys

ROOT = pathlib.Path(r"C:\1806VM2")
APPLY = "--apply" in sys.argv

LAYOUT = {
    "core": [
        "addr_1806.py",
        "codegen_1806.py",
        "expr_1806.py",
        "isa_1806.py",
        "pipeline_1806.py",
        "sym_cond_1806.py",
    ],
    "macros": [
        "macro_engine_1806.py",
        "macro11_compat.py",
        "macroasm_1806.py",
    ],
    "emu": [
        "dbg_1806.py",
        "e2e_1806_emu.py",
        "emu_1806.py",
    ],
    "tests": [
        "check_emu_wiring.py",
        "smoke_step2.py",
        "smoke_step3.py",
        "smoke_step3_macro.py",
        "supertest_macro11.py",
        "test_1806_suite.py",
    ],
    "tools": [
        "fix_if_cond.py",
    ],
    "data": [
        "k1806vm2_images.sqlite3",
    ],
    "docs": [
        "Правки.txt",
    ],
}

moves = [
    (ROOT / fname, ROOT / folder / fname, folder)
    for folder, files in LAYOUT.items()
    for fname in files
    if (ROOT / fname).exists()
]

print(f"MODE: {'APPLY' if APPLY else 'DRY-RUN'}")
for src, dst, folder in moves:
    print(f"  {src.name:26s} -> {folder}\\{src.name}")

if not APPLY:
    sys.exit(0)

stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
backup_dir = ROOT / "BACKUP" / f"pre_reorg_{stamp}"
backup_dir.mkdir(parents=True, exist_ok=True)
for src, _, _ in moves:
    shutil.copy2(src, backup_dir / src.name)

for folder in LAYOUT:
    target_dir = ROOT / folder
    target_dir.mkdir(parents=True, exist_ok=True)
    if folder in ("core", "macros", "emu", "tests"):
        init_py = target_dir / "__init__.py"
        if not init_py.exists():
            init_py.write_text("", encoding="utf-8")

for src, dst, _ in moves:
    shutil.move(str(src), str(dst))

for folder in ("core", "macros", "emu"):
    for fname in LAYOUT[folder]:
        shim = ROOT / fname
        mod = fname[:-3]
        shim.write_text(
            "import importlib, sys\n"
            f"if r'{ROOT}' not in sys.path:\n"
            f"    sys.path.insert(0, r'{ROOT}')\n"
            f"_m = importlib.import_module('{folder}.{mod}')\n"
            "globals().update({k: v for k, v in _m.__dict__.items() if not k.startswith('__')})\n",
            encoding="utf-8",
        )

(ROOT / "1806vm2_layout.pth").write_text("core\nmacros\nemu\ntests\n", encoding="utf-8")
print(f"DONE. Backup: {backup_dir}")
