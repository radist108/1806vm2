; lzk1022.asm
        .MACRO M A
        .ASCIIZ \A
        .ENDM
START:  M "A B"
        .END START
