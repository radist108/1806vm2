; m138.asm
START:  .IF 0
        .WORD 1
        .ELSE
        .WORD 2
        .ENDC
        HALT
        .END START
