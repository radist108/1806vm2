; lzk1123.asm
        .MACRO M A
        .WORD .NTYPE A
        .ENDM
START:  M "AB"
        .END START
