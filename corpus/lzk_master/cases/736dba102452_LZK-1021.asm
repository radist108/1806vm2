; lzk1021.asm
        .MACRO M A
        .WORD \A
        .ENDM
START:  M ,
        .END START
