.MACRO M
        NOP
        .ENDM
START:  .IFDEF M
        .WORD 1
        .ENDC
        M
        HALT
        .END START