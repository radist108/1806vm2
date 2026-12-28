; lzk1117.asm
        .MACRO M
1$:     NOP
        .MEXIT
        BR 1$
        .ENDM
START:  M
        .END START
