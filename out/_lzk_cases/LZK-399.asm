.MACRO M N
        .REPT \N
        NOP
        .ENDR
        .ENDM
START:  M 2
        HALT
        .END START