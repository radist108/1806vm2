.MACRO DELAY
1$:     SOB R4, 1$
        .ENDM
START:  DELAY
        DELAY
        HALT
        .END START