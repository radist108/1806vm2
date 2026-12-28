; lzk1057.asm
        .MACRO M A=B
        .WORD \A
        .ENDM
START:  M
        .END START
