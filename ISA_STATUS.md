# 1806VM2 — Срез поддержки MACRO-11 (по коду репозитория)

## Подтверждено в core/isa_1806.py
- Регистры: R0-R5, SP (R6), PC (R7)
- Zero/векторы: NOP, HALT, WAIT, RTI, BPT, IOT, RESET, RTT, EMT, TRAP
- Double/byte: MOV, MOVB, CMP, CMPB, BIT, BITB, BIC, BICB, BIS, BISB, ADD, SUB
- Ext/прочие: XOR, MUL, DIV, ASH, ASHC, JMP, JSR, SOB, RTS, MARK

## Подтверждено в core/codegen_1806.py и macros/directives_1806.py
- Данные: .BYTE, .WORD, .BLKB, .BLKW, .ASCII, .ASCIZ
- Секции/выравнивание: .EVEN, .ODD, .ORG, .END, .ASECT, .CSECT, .PSECT
- Макросы/условия: .MACRO, .IF, .IFNDEF, .ENDC

## Не найдено в текущем срезе (требует проверки / не включено)
- Условные/безусловные ветвления и однооперандные ALU-команды (сверить отдельные таблицы/модули)
- FPP/FIS, CIS, .RAD50, .FLT2/.FLT4, .MCALL и ОС-директивы RT-11/RSX-11

## Recent Verification (cd5b7b0)
- Corpus summary: `PASS: 4537, FAIL: 0` (`build/run_corpus.py`).
- `STR-V-007-LOCAL_CHAIN`: **RESOLVED** (multi-label local chains on one line preserved across `scope_local_labels` and `codegen_1806.py`).
- `STR-V-017-EIS_DIV`: **RESOLVED** (`ext` operand mapping separates source and register).
- `STR-V-018-EIS_ASH`: **RESOLVED** (`ext` operand mapping separates source and register).
- `STR-V-019-EIS_ASHC`: **RESOLVED** (`ext` operand mapping separates source and register).
- Guardrails: strict `[A]` alignment and `[Q]` even-register-pair checks kept intact; preserve any existing `XFAIL:strict_align` entries (e.g. `LZK-255`/`LZK-256`) if present in the table below.
