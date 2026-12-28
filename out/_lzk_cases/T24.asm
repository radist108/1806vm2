; T24.asm
        .REPT 3
        NOP
        .ENDR
        .IRP X,<1,2,3>
        .WORD \X
        .ENDR
        .END START