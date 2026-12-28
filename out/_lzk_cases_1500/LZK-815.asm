; lzk815.asm
        .MACRO M A
        .ASCIIZ \A
        .ENDM
START:  M "AB"
        .END START
