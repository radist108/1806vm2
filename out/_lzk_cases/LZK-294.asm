.MACRO M1
1$:     NOP
        BR 1$
        .ENDM
        .MACRO M2
1$:     NOP
        BR 1$
        .ENDM
START:  M1
        M2
        HALT
        .END START