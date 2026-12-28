.MACRO INNER
1$:     NOP
        .ENDM
        .MACRO OUTER
        INNER
1$:     NOP
        .ENDM
START:  OUTER
        HALT
        .END START