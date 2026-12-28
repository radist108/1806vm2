; lzk1138.asm
        .MACRO M
        .IRP X,<1,2>
        .WORD \X
        .ENDR
        .ENDM
START:  M
        .END START
