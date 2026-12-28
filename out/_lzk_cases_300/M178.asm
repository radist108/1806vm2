; m178.asm
        .MACRO M N
        .REPT \N
        NOP
        .ENDR
        .ENDM
START:  M 3
        HALT
        .END START
