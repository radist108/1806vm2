L1:     NOP
START:  .IF L1
        .WORD 1
        .ENDC
        HALT
        .END START