# 1806VM2 - Confirmed CPU Instruction Tables & Emulator Hooks

Date: 2026-12-31
Sources: asm1806_core.py, emu/emu_1806.py

## Assembler Tables (asm1806_core.py)
- OPS_0 (19): BPT, CCC, CLC, CLN, CLV, CLZ, HALT, IOT, NOP, RESET, RTI, RTS, RTT, SCC, SEC, SEN, SEV, SEZ, WAIT
- OPS_1 (29): ADC, ADCB, ASL, ASLB, ASR, ASRB, CLR, CLRB, COM, COMB, DEC, DECB, INC, INCB, JMP, MFPS, MTPS, NEG, NEGB, ROL, ROLB, ROR, RORB, SBC, SBCB, SWAB, SXT, TST, TSTB
- OPS_2 (12): ADD, BIC, BICB, BIS, BISB, BIT, BITB, CMP, CMPB, MOV, MOVB, SUB
- BRANCH_OPS (17 with aliases): BCC, BCS, BEQ, BGE, BGT, BHI, BHIS, BLE, BLO, BLOS, BLT, BMI, BNE, BPL, BR, BVC, BVS
- BYTE_OPS (19): ADCB, ASLB, ASRB, BICB, BISB, BITB, CLRB, CMPB, COMB, DECB, INCB, MFPS, MOVB, MTPS, NEGB, ROLB, RORB, SBCB, TSTB
- EIS_OPS (4): ASH, ASHC, DIV, MUL
- Totals: 100 entries across 6 dicts; 76 unique mnemonics across the union (note: BYTE_OPS overlaps OPS_0/OPS_1/OPS_2).

## Emulator Hooks (emu/emu_1806.py)
- Init: regs = [0] * 8; regs[6] = 0o000776; regs[7] = img["origin"]
- Timing/cycle table (line 21): BPT=67, RTI=43, RTT=43, HALT=0, WAIT=0, RESET=526
- Explicit loop exits (lines 250-251): HALT, WAIT

## Pending Verification / Gaps
- Instructions outside the 6 dicts: JSR and any special/extended opcodes in assembler or emulator.
- Execution & N/Z/V/C flags: actual decoding and flag updates for OPS_0, OPS_1, OPS_2, BRANCH_OPS, BYTE_OPS, EIS_OPS.
- Macro engine directives (`macros/macro_engine_1806.py`): full directive set, expansion rules, escaping, and diagnostics.
- Addressing modes & expressions: confirmed operand modes (`Rn`, `(Rn)`, `(Rn)+`, `-(Rn)`, indexed, indirect, literals) and operator precedence.
- Edge-case regressions: local labels `1$`..`99$`, comments (`;` vs `#`), shifts, and dotless forms (`EQU`, `LONG`).
