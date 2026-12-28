; m169.asm
        .MACRO M
        .WORD \?
        .ENDM
START:  M
        HALT
        .END START
