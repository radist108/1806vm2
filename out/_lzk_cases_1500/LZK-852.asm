; lzk852.asm
        .PSECT S1, REL
L1:     NOP
        .PSECT S2, REL
L2:     NOP
        .WORD L2-L1
        .END START
