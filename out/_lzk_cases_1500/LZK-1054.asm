; lzk1054.asm
        .MACRO M A
        .WORD .NCHR A
        .ENDM
START:  M ABC
        .END START
