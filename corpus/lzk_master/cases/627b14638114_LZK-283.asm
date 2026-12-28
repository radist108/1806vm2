START:  .IF 1
        .IF 0
        .WORD 1
        .ELSE
        .WORD 2
        .ENDC
        .ENDC
        HALT
        .END START