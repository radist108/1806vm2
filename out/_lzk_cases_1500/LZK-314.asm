.PSECT S1, ABS
L1:     NOP
        .PSECT S2, ABS
L2:     NOP
        .WORD L2-L1
        .END START