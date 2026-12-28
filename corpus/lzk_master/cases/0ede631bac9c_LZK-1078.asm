; lzk1078.asm
        .MACRO M1
1$:     NOP
        .ENDM
        .MACRO M2
1$:     NOP
        .ENDM
START:  M1
        M2
        .END START
