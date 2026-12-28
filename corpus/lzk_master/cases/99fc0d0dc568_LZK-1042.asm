; lzk1042.asm
        .MACRO DEF
        .MACRO INNER
        NOP
        .ENDM
        .ENDM
START:  DEF
        INNER
        .END START
