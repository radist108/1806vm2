; lzk810.asm
        .MACRO M
1$:     NOP
        BR 1$
        .ENDM
START:  M
        .END START
