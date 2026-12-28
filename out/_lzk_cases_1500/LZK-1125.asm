; lzk1125.asm
        .MACRO M A
        .WORD .NTYPE A
        .ENDM
START:  M 1+2
        .END START
