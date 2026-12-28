; lzk1032.asm
        .MACRO M
        .WORD \?
        .ENDM
START:  M
        .END START
