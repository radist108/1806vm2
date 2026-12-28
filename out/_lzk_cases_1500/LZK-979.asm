; lzk979.asm
        .MACRO M A
        .WORD .NARG
        .ENDM
START:  M 1
        .END START
