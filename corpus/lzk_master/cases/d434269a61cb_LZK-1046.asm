; lzk1046.asm
        .MACRO M
        .ASCIZ "ABC"
        .ENDM
START:  M
        .END START
