; lzk1111.asm
        .MACRO A
        .MACRO B
        NOP
        .ENDM
        .ENDM
START:  A
        B
        .END START
