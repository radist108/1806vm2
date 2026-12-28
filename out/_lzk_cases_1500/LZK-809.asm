; lzk809.asm
        .MACRO A
        NOP
        .ENDM
        .MACRO B
        A
        .ENDM
        .MACRO C
        B
        .ENDM
START:  C
        .END START
