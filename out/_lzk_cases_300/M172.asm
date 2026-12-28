; m172.asm
        .MACRO M A, B
        .WORD \A, \B
        .ENDM
START:  M , 5
        HALT
        .END START
