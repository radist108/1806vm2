; lzk1119.asm
        .MACRO M
        .REPT 100
        NOP
        .ENDR
        .ENDM
START:  M
        .END START
