; lzk1088.asm
        .MACRO M A
        .WORD \A
        .ENDM
START:  M 177777
        .END START
