; T23.asm
        .MACRO M A, B
        .WORD \A, \B
        .ENDM
START:  M <1,2>, 3
        M , 4
        .END START