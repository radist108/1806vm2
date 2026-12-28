; m165.asm
        .MACRO M A=B
        .WORD \A
        .ENDM
START:  M
        HALT
        .END START
