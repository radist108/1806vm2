; lzk1071.asm
        .MACRO M
        .REPT -1
        NOP
        .ENDR
        .ENDM
START:  M
        .END START
