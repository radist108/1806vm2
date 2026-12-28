; lzk801.asm
        .MACRO M
        .WORD \N
        .ENDM
START:  M 5
        .END START
