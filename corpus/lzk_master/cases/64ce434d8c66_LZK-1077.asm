; lzk1077.asm
        .MACRO M
1$:     NOP
2$:     NOP
        BR 1$
        BR 2$
        .ENDM
START:  M
        .END START
