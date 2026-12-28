N       .EQU 1
START:  .IFDEF N
        .WORD 1
        .ENDC
        HALT
        .END START