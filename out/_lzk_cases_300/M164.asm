; m164.asm
        .MACRO M A=B
        .WORD \A
        .ENDM
START:  M A=5
        HALT
        .END START
