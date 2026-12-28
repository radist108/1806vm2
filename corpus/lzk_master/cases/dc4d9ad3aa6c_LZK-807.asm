; lzk807.asm
        .MACRO A
        NOP
        .ENDM
        .MACRO B
        A
        .ENDM
START:  B
        .END START
