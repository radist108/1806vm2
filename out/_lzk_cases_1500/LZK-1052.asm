; lzk1052.asm
        .MACRO M
        .IRPC X,AB
        .BYTE \X
        .ENDR
        .ENDM
START:  M
        .END START
