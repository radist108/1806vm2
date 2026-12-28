.MACRO M
        .REPT 2
1$:     NOP
        .ENDR
        BR 1$
        .ENDM
START:  M
        HALT
        .END START