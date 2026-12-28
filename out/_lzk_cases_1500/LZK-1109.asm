; lzk1109.asm
        .MACRO M
        .IRP X,<1,2>
        .IF \X
        .WORD \X
        .ENDC
        .ENDR
        .ENDM
START:  M
        .END START
