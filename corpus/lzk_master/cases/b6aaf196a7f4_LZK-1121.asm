; lzk1121.asm
        .MACRO M A, B, C
        .WORD .NARG
        .ENDM
START:  M , ,
        .END START
