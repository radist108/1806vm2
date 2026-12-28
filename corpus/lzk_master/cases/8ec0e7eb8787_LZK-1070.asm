; lzk1070.asm
        .MACRO M
        .REPT 0
        NOP
        .ENDR
        .ENDM
START:  M
        .END START
