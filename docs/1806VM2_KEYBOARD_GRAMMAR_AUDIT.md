# 1806VM2 - Audit of Macro Assembler Source Line Structure

Date: 2026-12-31
Statuses: [CONFIRMED] | [PARTIAL] | [UNCONFIRMED]

## 1. Label
- [CONFIRMED] Line/address labels; `_LABEL_RE` in `macros/macro_engine_1806.py` updated for Cyrillic, `$`, and `XOR_STEP` labels.
- [PARTIAL] Numeric local labels `1$`..`99$` with `.ENABL LSB` / `.DSABL LSB` (needs dedicated regression test).
- [UNCONFIRMED] Macro name in label field (`SAVREG MACRO`).

## 2. Operation Mnemonic
- 2.1. Machine instructions:
  - [PARTIAL] Core/20k execution and EIS (`MUL 070000`, `DIV 071000`, `ASH 072000`, `ASHC 073000` in `EIS_OPS`). Full core opcode table and `N/Z/V/C` flags in `emu/emu_1806.py` need verification.
- 2.2. Directives / pseudo-ops:
  - [PARTIAL] `.MACRO`/`.ENDM`, `.MDELETE`, `.REPT`/`.IRP`/`.IRPC`/`.ENDR`, `.ASECT`/`.ABS.`, `.SAVE`/`.RESTORE`, `.WORD`, `.BYTE`, `.BLKB`, `.BLKW`, `.RAD50`, `.PACKED`, `.ODD`, `.EVEN`, `.RADIX`, `.WEAK`, `.GLOBL`, `.IF`..`.ENDC`, `.IIF`, `.ERROR`, `.PRINT`, `.REM`, `.CROSS`/`.NOCROSS`, `.ENABL`/`.DSABL`, `.LIST`/`.NLIST`, `.END`.
  - [UNCONFIRMED] Dotless/external forms (`EQU`, `LONG`, `.align`).
- 2.3. Macro names:
  - [PARTIAL] Expansion in 20k corpus (`unexpanded=0`), needs standalone custom macro suite.

## 3. Operands / Parameters
- 3.1. Formal parameters: [PARTIAL] defaults, named `name=value`, concatenation `'`, local labels `LABEL?`.
- 3.2. Actual parameters: [CONFIRMED] for 20k corpus; [PARTIAL] for `(ALPHA)` style.
- 3.3. Expressions: [PARTIAL] `ExprParser` (`^R`, bitwise/logic, shifts, `U` diagnostic); [UNCONFIRMED] `(LABEL-(.+4))>>2`.

## 4. Comments
- [PARTIAL] `;` comments (`strip_comment`); not emitted in generated 20k corpus.
- [UNCONFIRMED] `#` as comment marker (typically immediate operand).

## 5. Key Distinctions
- [CONFIRMED] Macro vs machine instruction, definition vs invocation, formal vs actual parameters gated by `scripts/gate_20k.py` (20000/20000 valid, 2000/2000 neg ASM_ERR, unexpanded=0).
