; lzk1063.asm
        .MACRO M A
        .ASCIIZ \A
        .ENDM
START:  M "ABC"
        .END START
