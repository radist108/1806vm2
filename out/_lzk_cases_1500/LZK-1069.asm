; lzk1069.asm
        .MACRO INNER
        NOP
        .MEXIT
        .ENDM
        .MACRO OUTER
        INNER
        HALT
        .ENDM
START:  OUTER
        .END START
