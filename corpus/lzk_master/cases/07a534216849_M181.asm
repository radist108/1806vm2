; m181.asm
        .MACRO M
        NOP
        .MEXIT
        HALT
        .ENDM
START:  M
        HALT
        .END START
