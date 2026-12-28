; lzk1064.asm
        .MACRO M A, B
        .WORD \A, \B
        .ENDM
START:  M , 5
        .END START
