; lzk1095.asm
        .MACRO M A, B, C
        .WORD \A, \B, \C
        .ENDM
START:  M , ,
        .END START
