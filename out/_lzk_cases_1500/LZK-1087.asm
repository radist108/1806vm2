; lzk1087.asm
        .MACRO M A
        .WORD \A
        .ENDM
START:  M -1
        .END START
