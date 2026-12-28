; lzk1043.asm
        .MACRO M
L1:     NOP
1$:     NOP
        BR 1$
        .ENDM
START:  M
        .END START
