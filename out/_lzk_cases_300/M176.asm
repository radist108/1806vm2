; m176.asm
        .MACRO A
        NOP
        .ENDM
        .MACRO B
        A
        .ENDM
START:  B
        HALT
        .END START
