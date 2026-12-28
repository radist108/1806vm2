; lzk1034.asm
        .MACRO M A
        .WORD \A
        .ENDM
START:  M 000008
        .END START
