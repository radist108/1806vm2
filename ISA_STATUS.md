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
