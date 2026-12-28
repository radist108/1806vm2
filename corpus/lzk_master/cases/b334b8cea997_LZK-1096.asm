; lzk1096.asm
        .MACRO M A=1, B=2, C=3, D=4
        .WORD \A, \B, \C, \D
        .ENDM
START:  M B=5
        .END START
