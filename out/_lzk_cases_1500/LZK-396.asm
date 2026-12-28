.MACRO OUTER
        .MACRO INNER
        NOP
        .ENDM
        INNER
        .ENDM
START:  OUTER
        HALT
        .END START