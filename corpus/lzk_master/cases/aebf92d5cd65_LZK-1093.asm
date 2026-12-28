; lzk1093.asm
        .MACRO M A
        .WORD \A
        .ENDM
START:  M 'A'
        .END START
