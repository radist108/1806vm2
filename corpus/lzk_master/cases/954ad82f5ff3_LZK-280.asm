N       .EQU 1
START:  .IFNDEF N
        .WORD 1
        .ENDC
        HALT
        .END START