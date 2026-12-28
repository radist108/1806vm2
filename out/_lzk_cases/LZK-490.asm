.MACRO M
        NOP
        .ENDM
START:  .IFNDEF M
        .WORD 1
        .ENDC
        M
        HALT
        .END START