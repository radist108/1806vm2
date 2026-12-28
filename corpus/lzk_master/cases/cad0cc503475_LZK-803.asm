; lzk803.asm
        .MACRO M X
        .WORD \X
        .ENDM
START:  M 5
        .END START
