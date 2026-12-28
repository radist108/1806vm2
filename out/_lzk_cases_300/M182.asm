; m182.asm
        .MACRO M A, B
        .WORD .NARG
        .ENDM
START:  M 1, 2
        HALT
        .END START
