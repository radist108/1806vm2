; m143.asm
START:  .IRP X,<1,2,3>
        .WORD \X
        .ENDR
        HALT
        .END START
