; lzk1116.asm
        .MACRO M A
        .WORD \A
        .ENDM
START:  M 5
        .END START
