; m230.asm
START:  .IF 1/0
        .WORD 1
        .ENDC
        HALT
        .END START
