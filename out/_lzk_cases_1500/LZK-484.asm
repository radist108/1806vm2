START:  .IF 1&1
        .WORD 1
        .ENDC
        .IF 1|0
        .WORD 2
        .ENDC
        .IF 1^1
        .WORD 3
        .ENDC
        HALT
        .END START