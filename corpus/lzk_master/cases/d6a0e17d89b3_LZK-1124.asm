; lzk1124.asm
        .MACRO M A
        .WORD .NTYPE A
        .ENDM
START:  M 'A'
        .END START
