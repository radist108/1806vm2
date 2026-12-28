; lzk1090.asm
        .MACRO M A
        .WORD \A
        .ENDM
START:  M ^D10
        .END START
