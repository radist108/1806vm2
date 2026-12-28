.MACRO INNER
        NOP
        .ENDM
        .MACRO OUTER
        INNER
        INNER
        .ENDM
START:  OUTER
        HALT
        .END START