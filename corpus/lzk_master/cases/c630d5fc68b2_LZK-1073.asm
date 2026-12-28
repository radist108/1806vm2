; lzk1073.asm
        .MACRO M
        .IRPC X,""
        NOP
        .ENDR
        .ENDM
START:  M
        .END START
