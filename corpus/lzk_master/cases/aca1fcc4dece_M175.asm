; m175.asm
        .MACRO M
1$:     NOP
        .ENDM
START:  M
        M
        HALT
        .END START
