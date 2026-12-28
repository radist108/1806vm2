N       .SET 0
START:  .IF N
        .WORD 1
        .ELSE
        .WORD 2
        .ENDC
N       .SET 1
        .IF N
        .WORD 3
        .ENDC
        HALT
        .END START