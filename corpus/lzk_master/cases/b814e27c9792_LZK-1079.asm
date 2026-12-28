; lzk1079.asm
        .MACRO M
L1:     NOP
1$:     NOP
        .ENDM
START:  M
        .END START
