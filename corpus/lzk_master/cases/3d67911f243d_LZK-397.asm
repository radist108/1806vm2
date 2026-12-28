.IF 1
        .MACRO M
        NOP
        .ENDM
        .ENDC
START:  M
        HALT
        .END START