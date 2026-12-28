; lzk1030.asm
        .MACRO M A
        .WORD .NCHR A
        .ENDM
START:  M ABC
        .END START
