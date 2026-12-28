; m140.asm
        .MACRO M
        NOP
        .ENDM
START:  M
        HALT
        .END START
