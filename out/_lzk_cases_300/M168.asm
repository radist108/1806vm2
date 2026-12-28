; m168.asm
        .MACRO M X
        .WORD \X
        .ENDM
START:  M 5
        HALT
        .END START
