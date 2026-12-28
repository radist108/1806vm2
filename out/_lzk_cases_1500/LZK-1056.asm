; lzk1056.asm
        .MACRO M A=B
        .WORD \A
        .ENDM
START:  M A=5
        .END START
