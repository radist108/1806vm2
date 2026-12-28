; m183.asm
        .MACRO M A
        .WORD .NCHR A
        .ENDM
START:  M ABC
        HALT
        .END START
