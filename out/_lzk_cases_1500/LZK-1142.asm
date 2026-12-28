; lzk1142.asm
        .MACRO M A
        .WORD .NTYPE A
        .ENDM
START:  M 5
        .END START
