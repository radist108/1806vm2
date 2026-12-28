; lzk1089.asm
        .MACRO M A
        .WORD \A
        .ENDM
START:  M 10.
        .END START
