; lzk1058.asm
        .MACRO M A=1, B=2
        .WORD \A, \B
        .ENDM
START:  M B=5
        .END START
