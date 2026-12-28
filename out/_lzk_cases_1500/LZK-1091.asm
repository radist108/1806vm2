; lzk1091.asm
        .MACRO M A
        .WORD \A
        .ENDM
START:  M ^X0A
        .END START
