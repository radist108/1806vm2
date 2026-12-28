; lzk1097.asm
        .MACRO A X
        .WORD \X
        .ENDM
        .MACRO B X
        A \X
        .ENDM
START:  B 5
        .END START
