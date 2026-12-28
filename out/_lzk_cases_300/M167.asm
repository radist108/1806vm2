; m167.asm
        .MACRO M
        .WORD \N1, \N2
        .ENDM
START:  M 1, 2
        HALT
        .END START
