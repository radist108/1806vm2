; lzk811.asm
        .MACRO M
1$:     NOP
        .ENDM
START:  M
        M
        .END START
