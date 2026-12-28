; lzk1059.asm
        .MACRO M A, B=2
        .WORD \A, \B
        .ENDM
START:  M 1
        .END START
