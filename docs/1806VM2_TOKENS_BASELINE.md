# 1806VM2 - Baseline of Observed Tokens & Directives

Date: 2026-12-31
Sources: asm1806_core.py, emu/emu_1806.py, docs/1806VM2_KEYBOARD_GRAMMAR_AUDIT.md, docs/1806VM2_CPU_INSTRUCTIONS.md

## 1. Confirmed in Code / Output (this session)
- EIS_OPS (4): ASH, ASHC, DIV, MUL
- BRANCH_OPS (17 with aliases): BCC, BCS, BEQ, BGE, BGT, BHI, BHIS, BLE, BLO, BLOS, BLT, BMI, BNE, BPL, BR, BVC, BVS
- BYTE_OPS (19): ADCB, ASLB, ASRB, BICB, BISB, BITB, CLRB, CMPB, COMB, DECB, INCB, MFPS, MOVB, MTPS, NEGB, ROLB, RORB, SBCB, TSTB
- Emulator hooks / timing: BPT, HALT, IOT, NOP, RESET, RTI, RTS, RTT, WAIT; regs[0..7], SP (regs[6]), PC (regs[7])
- Audit / gate markers: CONFIRMED, PARTIAL, UNCONFIRMED, OK, DIAG, ASM_ERR

## 2. Context / Reference / Needs Verification
- Core / 1-op / 2-op tables: MOV (full OPS_0, 1-op, 2-op dictionaries not yet dumped)
- Macro & repeat directives: .MACRO, .ENDM, .MDELETE, .REPT, .IRP, .IRPC, .ENDR, ', ?, =, ==
- Sections & location: .ASECT, .ABS., .SAVE, .RESTORE, ., .WEAK, .GLOBL
- Data & radix: .WORD, .BYTE, .BLKB, .BLKW, .RAD50, .PACKED, .ODD, .EVEN, .RADIX, ^R, RAD50_CHARS
- Conditionals: .IF, .IFDF, .IFNDF, .IFT, .IFF, .IFTF, .ENDC, .IIF
- Diagnostics & listings: .ERROR, .PRINT, .REM, ;, E, P, R, U, .CROSS, .NOCROSS
- .ENABL / .DSABL flags: ABS, AMA, CDR, CRF, FPT, GBL, LC, LCM, LSB, MCL, PNC, REG
- .LIST / .NLIST flags: SEQ, LOC, BIN, BEX, SRC, COM, MD, MC, ME, MEB, CND, LD, TTM, SYM
- Expressions & addressing: OR, XOR, AND, shifts, arithmetic, unary ops, -(R4), N, Z, V, C, 1$..99$, Cyrillic/$ labels
