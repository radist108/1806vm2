; lzk1060.asm
        .MACRO M A=B
        .WORD \A
        .ENDM
START:  M A=
        .END START
