; lzk1120.asm
        .MACRO M
        .IRP X,<1,2,3,4,5,6,7,8,9,10>
        .WORD \X
        .ENDR
        .ENDM
START:  M
        .END START
