; m144.asm
START:  .IRPC X,ABC
        .BYTE \X
        .ENDR
        HALT
        .END START
