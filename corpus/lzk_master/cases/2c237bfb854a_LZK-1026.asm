; lzk1026.asm
        .MACRO M
1$:     NOP
        .REPT 2
        BR 1$
        .ENDR
        .ENDM
START:  M
        .END START
