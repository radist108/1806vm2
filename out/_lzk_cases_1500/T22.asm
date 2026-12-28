; T22.asm
        .MACRO DELAY
1$:     SOB R4, 1$
        .ENDM
START:  DELAY
        DELAY
        .END START