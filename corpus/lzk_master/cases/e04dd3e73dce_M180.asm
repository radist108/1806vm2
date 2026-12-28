; m180.asm
        .MACRO M
        .IRP X,<1,2,3>
        .WORD \X
        .ENDR
        .ENDM
START:  M
        HALT
        .END START
