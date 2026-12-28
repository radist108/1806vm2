; m177.asm
        .MACRO DEF
        .MACRO INNER
        NOP
        .ENDM
        .ENDM
START:  DEF
        INNER
        HALT
        .END START
