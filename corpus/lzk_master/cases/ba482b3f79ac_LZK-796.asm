; lzk796.asm
        .MACRO M A, B
        .WORD \A, \B
        .ENDM
START:  M 1, 2
        .END START
