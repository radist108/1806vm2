from __future__ import annotations

import json
import shutil
from pathlib import Path


CASES: list[tuple[str, str, str]] = [
    # --- 1. Макросы: базовые, параметры, пустые аргументы, локальные метки ---
    (
        "01_macro_basic_ok",
        "OK",
        """.TITLE MACRO_BASIC
.MACRO MOV2 DST, SRC
    MOV SRC, DST
.ENDM
    MOV2 R0, R1
    MOV2 R2, R3
.END
""",
    ),
    (
        "02_macro_default_params_ok",
        "OK",
        """.MACRO ADDI DST, VAL=1
    ADD VAL, DST
.ENDM
    ADDI R0
    ADDI R1, 5
.END
""",
    ),
    (
        "03_macro_local_labels_ok",
        "OK",
        """.MACRO SPIN N
    MOV N, R0
10$:
    DEC R0
    BNE 10$
.ENDM
    SPIN R2
    SPIN R3
.END
""",
    ),
    (
        "04_macro_nested_ok",
        "OK",
        """.MACRO INNER X
    INC X
.ENDM
.MACRO OUTER Y
    INNER Y
    ADD Y, R0
.ENDM
    OUTER R1
.END
""",
    ),
    # --- 2. Повторы: .REPT, .IRP, .IRPC ---
    (
        "05_rept_basic_ok",
        "OK",
        """.REPT 4
    NOP
.ENDR
.END
""",
    ),
    (
        "06_irp_list_ok",
        "OK",
        """.IRP REG, R0, R1, R2, R3
    CLR REG
.ENDR
.END
""",
    ),
    (
        "07_irpc_chars_ok",
        "OK",
        """.IRPC CH, ABC
    .BYTE 'CH
.ENDR
.END
""",
    ),
    # --- 3. Условная сборка ---
    (
        "08_if_cond_ok",
        "OK",
        """FEAT = 1
.IF FEAT
    MOV #1, R0
.IFF
    CLR R0
.ENDC
.END
""",
    ),
    (
        "09_ifdef_ifndef_ok",
        "OK",
        """.IFNDEF ARCH_1806
ARCH_1806 = 1
.ENDC
.IFDEF ARCH_1806
    NOP
.ENDC
.END
""",
    ),
    (
        "10_nested_conditionals_ok",
        "OK",
        """A = 1
B = 0
.IF A
    .IF B
        CLR R0
    .IFF
        INC R0
    .ENDC
.ENDC
.END
""",
    ),
    # --- 4. Числа, выражения, счётчик локации, выравнивание ---
    (
        "11_radixes_expr_ok",
        "OK",
        """BASE = 100
    .WORD BASE + 4
.END
""",
    ),
    (
        "12_dot_align_blocks_ok",
        "OK",
        """. = 1000
BUF:
    .BLKB 3
    .EVEN
WORD_TBL:
    .BLKW 2
    .END
""",
    ),
    (
        "13_forward_ref_ok",
        "OK",
        """    BR DONE
    NOP
DONE:
    HALT
.END
""",
    ),
    # --- 5. Режимы адресации и данные ---
    (
        "14_addr_modes_ok",
        "OK",
        """    MOV #12, R0
    MOV (R1), R2
    MOV (R1)+, R3
    MOV -(R4), R5
    MOV 4(R5), R0
.END
""",
    ),
    (
        "15_ascii_strings_ok",
        "OK",
        """MSG:
    .ASCIZ /HELLO/
    .ASCII "1806"
    .EVEN
.END
""",
    ),
    # --- 6. Негативные кейсы: ожидаем DIAG, но НЕ EXC ---
    (
        "16_unclosed_macro_diag",
        "DIAG",
        """.MACRO BROKEN X
    MOV X, R0
.END
""",
    ),
    (
        "17_unclosed_rept_diag",
        "DIAG",
        """.REPT 3
    NOP
.END
""",
    ),
    (
        "18_unclosed_if_diag",
        "DIAG",
        """.IF 1
    NOP
.END
""",
    ),
    (
        "19_undef_symbol_diag",
        "DIAG",
        """    MOV MISSING_SYM, R0
.END
""",
    ),
    (
        "20_bad_expr_diag",
        "DIAG",
        """    .WORD (1 + * 2
.END
""",
    ),
]


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    out_dir = root / "corpus" / "macro_matrix"
    cases_dir = out_dir / "cases"
    if cases_dir.exists():
        shutil.rmtree(cases_dir)
    cases_dir.mkdir(parents=True, exist_ok=True)

    manifest = []
    for name, expected, src in CASES:
        rel = f"cases/{name}.asm"
        (out_dir / rel).write_text(src.lstrip("\n"), encoding="utf-8")
        manifest.append({"name": name, "path": rel, "expected": expected})

    (out_dir / "manifest.json").write_text(
        json.dumps({"corpus": "macro_matrix", "cases": manifest}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Generated {len(manifest)} cases in {out_dir}")


if __name__ == "__main__":
    main()