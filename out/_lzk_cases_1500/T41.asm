; T41.asm
START:  BR L1
        .WORD L1
        .WORD L1-L0
L0:     NOP
L1:     NOP
        .END START