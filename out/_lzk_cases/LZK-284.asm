.MACRO M A, B, C
        .WORD \A, \B, \C
        .ENDM
START:  M 1, 2, 3
        HALT
        .END START