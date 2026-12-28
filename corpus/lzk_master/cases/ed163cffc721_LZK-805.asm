; lzk805.asm
        .MACRO M X
        .ASCIIZ \X
        .ENDM
START:  M "AB"
        .END START
