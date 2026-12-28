; lzk1024.asm
        .MACRO M X
        .WORD \X, \X
        .ENDM
START:  M 5
        .END START
