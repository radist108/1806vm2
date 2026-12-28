; m184.asm
        .MACRO M A
        .WORD .NTYPE A
        .ENDM
START:  M 5
        HALT
        .END START
