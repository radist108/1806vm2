; lzk1044.asm
        .MACRO M
        .WORD 1,2,3
        .ENDM
START:  M
        .END START
