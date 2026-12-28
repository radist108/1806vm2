; lzk1131.asm
        .MACRO M A
        .ASCIIZ "A\A B"
        .ENDM
START:  M 1
        .END START
