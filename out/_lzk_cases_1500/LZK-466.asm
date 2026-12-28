.MACRO M
1$:     NOP
2$:     NOP
3$:     NOP
        BR 1$
        BR 2$
        BR 3$
        .ENDM
START:  M
        HALT
        .END START