.MACRO M A, B
        .WORD \A, \B
        .ENDM
START:  M 1
        HALT
        .END START