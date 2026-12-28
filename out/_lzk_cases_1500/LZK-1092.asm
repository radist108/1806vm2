; lzk1092.asm
        .MACRO M A
        .WORD \A
        .ENDM
START:  M ^O12
        .END START
