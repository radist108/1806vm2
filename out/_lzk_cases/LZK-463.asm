.MACRO M1
1$:     NOP
        .ENDM
        .MACRO M2
        BR 1$
        .ENDM
START:  M1
        M2
        HALT
        .END START