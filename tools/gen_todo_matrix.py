from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(r"C:\1806VM2")
CORPUS_DIR = ROOT / "corpus" / "macro_matrix"
CASES_DIR = CORPUS_DIR / "cases"
MANIFEST_PATH = CORPUS_DIR / "manifest.json"
CASES_DIR.mkdir(parents=True, exist_ok=True)

ITEMS = [
    ("01_mdelete", "1. Macros", ".MDELETE"),
    ("02_error_dir", "1. Macros", ".ERROR"),
    ("03_print_dir", "1. Macros", ".PRINT"),
    ("04_rad50", "2. Data", ".RAD50"),
    ("05_packed", "2. Data", ".PACKED"),
    ("06_odd", "2. Data", ".ODD"),
    ("07_asect", "3. Sections", ".ASECT"),
    ("08_save", "3. Sections", ".SAVE"),
    ("09_restore", "3. Sections", ".RESTORE"),
    ("10_weak", "4. Symbols", ".WEAK"),
    ("11_iif", "5. Conditionals", ".IIF"),
    ("12_macro_concat_apos", "6. MacroOps", "Concat operator '"),
    ("13_macro_kw_args", "6. MacroOps", "Keyword arguments"),
    ("14_rem", "7. Misc", ".REM"),
    ("15_cross_nocross", "7. Misc", ".CROSS/.NOCROSS"),
    ("16_enabl_dsabl", "7. Misc", ".ENABL/.DSABL"),
    ("17_list_nlist_ext", "8. Listing", ".LIST/.NLIST extended"),
]

def build_case(slug: str, feature: str, k: int) -> tuple[str, str]:
    expect_diag = (k % 5 == 0)
    expected = "DIAG" if expect_diag else "OK"

    if slug == "01_mdelete":
        if expect_diag:
            body = (
                ".MACRO M_TMP X\n        MOV X, R0\n.ENDM\n"
                ".MDELETE M_TMP\nSTART:  M_TMP #1\n        .END START\n"
            )
        else:
            body = (
                ".MACRO M_TMP X\n        MOV X, R0\n.ENDM\n"
                "        M_TMP #" + f"{k:o}\n"
                ".MDELETE M_TMP\n"
                ".MACRO M_TMP Y\n        ADD Y, R0\n.ENDM\n"
                "START:  M_TMP #2\n        .END START\n"
            )
    elif slug == "02_error_dir":
        if expect_diag:
            body = f'START:  .ERROR "forced error {k}"\n        .END START\n'
        else:
            body = f'.IF 0\n        .ERROR "suppressed {k}"\n.ENDC\nSTART:  NOP\n        .END START\n'
    elif slug == "03_print_dir":
        if expect_diag:
            body = f'START:  .PRINT "print diag P {k}"\n        .END START\n'
        else:
            body = f'START:  MOV #{k:o}, R0\n        .END START\n'
    elif slug == "04_rad50":
        if expect_diag:
            body = 'START:  .RAD50 "BAD_UNCLOSED\n        .END START\n'
        else:
            body = f'START:  .RAD50 "ABC", "D{k % 10}F"\n        .END START\n'
    elif slug == "05_packed":
        if expect_diag:
            body = 'START:  .PACKED "UNTERMINATED\n        .END START\n'
        else:
            body = f'START:  .PACKED "AB", "CD"\n        .END START\n'
    elif slug == "06_odd":
        if expect_diag:
            body = 'START:  .ODD\n        .WORD 1234\n        .END START\n'
        else:
            body = f'START:  .BYTE {k & 0o77:o}\n        .ODD\n        .BYTE 77\n        .END START\n'
    elif slug == "07_asect":
        if expect_diag:
            body = 'START:  .ASECT\n        . = BAD_SYM\n        .END START\n'
        else:
            body = f'        .ASECT\n        . = {0o1000 + (k * 2):o}\nSTART:  NOP\n        .END START\n'
    elif slug == "08_save":
        if expect_diag:
            body = 'START:  .RESTORE\n        .END START\n'
        else:
            body = f'START:  .SAVE\n        MOV #{k:o}, R0\n        .END START\n'
    elif slug == "09_restore":
        if expect_diag:
            body = 'START:  .RESTORE\n        .RESTORE\n        .END START\n'
        else:
            body = f'START:  .SAVE\n        MOV #1, R1\n        .RESTORE\n        MOV #{k:o}, R0\n        .END START\n'
    elif slug == "10_weak":
        if expect_diag:
            body = 'START:  .WEAK\n        .END START\n'
        else:
            body = f'        .WEAK EXT_W_{k}\nSTART:  MOV EXT_W_{k}, R0\n        .END START\n'
    elif slug == "11_iif":
        if expect_diag:
            body = 'START:  .IIF EQ\n        .END START\n'
        else:
            body = f'START:  .IIF NE, {k}, MOV #1, R0\n        .END START\n'
    elif slug == "12_macro_concat_apos":
        if expect_diag:
            body = '.MACRO BAD_C P\n        MOV P\'MISSING, R0\n.ENDM\nSTART:  BAD_C R1\n        .END START\n'
        else:
            body = (
                ".MACRO BLK_GEN CNT, SZ\n"
                "        .BLK'SZ CNT\n"
                ".ENDM\n"
                "START:  BLK_GEN 2, W\n"
                "        .END START\n"
            )
    elif slug == "13_macro_kw_args":
        if expect_diag:
            body = '.MACRO KW_M A, B\n        ADD A, B\n.ENDM\nSTART:  KW_M UNKNOWN_KW=1\n        .END START\n'
        else:
            body = (
                ".MACRO KW_M SRC=R1, DST=R0\n"
                "        MOV SRC, DST\n"
                ".ENDM\n"
                "START:  KW_M DST=R2, SRC=R1\n"
                "        .END START\n"
            )
    elif slug == "14_rem":
        if expect_diag:
            body = 'START:  .REM %\n        MOV #1, R0\n        .END START\n'
        else:
            body = f'        .REM @\n        unclosed-style comment {k}\n        @\nSTART:  NOP\n        .END START\n'
    elif slug == "15_cross_nocross":
        if expect_diag:
            body = 'START:  .CROSS EXTRA_ARG\n        .END START\n'
        else:
            body = f'        .CROSS\nSTART:  MOV #{k:o}, R0\n        .NOCROSS\n        .END START\n'
    elif slug == "16_enabl_dsabl":
        if expect_diag:
            body = 'START:  .ENABL BOGUS_OPT\n        .END START\n'
        else:
            body = f'        .ENABL AMA, LC\n        .DSABL AMA\nSTART:  MOV #{k:o}, R0\n        .END START\n'
    else:  # 17_list_nlist_ext
        if expect_diag:
            body = 'START:  .LIST BOGUS_FLD\n        .END START\n'
        else:
            body = f'        .NLIST ME\n        .LIST BIN, BEX, MEB, SYM\nSTART:  MOV #{k:o}, R0\n        .END START\n'

    header = f"; Feature: {feature} ({slug}) | case {k}/20 | expected={expected}\n"
    return header + body, expected

manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8")) if MANIFEST_PATH.exists() else {"cases": []}
cases = manifest.get("cases", [])
existing_files = {c.get("file") for c in cases}

next_num = len(cases) + 1
added = 0

for item_idx, (slug, group, feature) in enumerate(ITEMS, start=1):
    for k in range(1, 21):
        fname = f"{next_num:03d}_{slug}_{k:02d}_{'diag' if k % 5 == 0 else 'ok'}.asm"
        next_num += 1
        if fname in existing_files:
            continue
        content, expected = build_case(slug, feature, k)
        (CASES_DIR / fname).write_text(content, encoding="utf-8")
        cases.append({
            "file": fname,
            "group": group,
            "feature": feature,
            "item_index": item_idx,
            "case_num": k,
            "expected": expected,
        })
        added += 1

manifest["total_cases"] = len(cases)
manifest["cases"] = cases
MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Added={added}, Total={len(cases)}")