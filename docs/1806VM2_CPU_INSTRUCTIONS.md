# 1806VM2 - Confirmed CPU Instruction Tables & Emulator Hooks

Date: 2026-12-31
Sources: asm1806_core.py, emu/emu_1806.py

## Assembler Tables (asm1806_core.py)
- BRANCH_OPS (17): BCC, BCS, BEQ, BGE, BGT, BHI, BHIS, BLE, BLO, BLOS, BLT, BMI, BNE, BPL, BR, BVC, BVS
- BYTE_OPS (19): ADCB, ASLB, ASRB, BICB, BISB, BITB, CLRB, CMPB, COMB, DECB, INCB, MFPS, MOVB, MTPS, NEGB, ROLB, RORB, SBCB, TSTB
- EIS_OPS (4): ASH, ASHC, DIV, MUL
- Pending output: OPS_0 / 1-op / 2-op tables not yet captured in full.

## Emulator Hooks (emu/emu_1806.py)
- Init: regs = [0] * 8; regs[6] = 0o000776; regs[7] = img["origin"]
- Timing/cycle table (line 21): BPT=67, RTI=43, RTT=43, HALT=0, WAIT=0, RESET=526
- Explicit loop exits (lines 250-251): HALT, WAIT
- Pending verification: execution & N/Z/V/C flags for BRANCH_OPS, BYTE_OPS, EIS_OPS.
