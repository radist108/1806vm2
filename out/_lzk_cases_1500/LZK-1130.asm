; lzk1130.asm
        .MACRO M A
        .ASCIIZ "X\A"
        .ENDM
START:  M 1
        .END START
