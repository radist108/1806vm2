START:  .IF 1
        .MACRO M
        NOP
        .ENDM
        .ENDC
        M
        HALT
        .END START