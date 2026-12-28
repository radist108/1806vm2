.MACRO M A
        .IF \A
        NOP
        .ENDC
        .ENDM
START:  M 1
        M 0
        HALT
        .END START