; lzk1110.asm
        .MACRO M
        .IRPC X,AB
        .REPT 2
        .BYTE \X
        .ENDR
        .ENDR
        .ENDM
START:  M
        .END START
