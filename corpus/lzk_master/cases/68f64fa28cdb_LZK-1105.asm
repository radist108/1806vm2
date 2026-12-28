; lzk1105.asm
        .MACRO M
        .MACRO INNER
        NOP
        .ENDM
        .ENDM
START:  M
        INNER
        .END START
