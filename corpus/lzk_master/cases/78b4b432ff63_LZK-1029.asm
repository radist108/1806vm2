; lzk1029.asm
        .MACRO M A, B
        .WORD .NARG
        .ENDM
START:  M 1, 2
        .END START
