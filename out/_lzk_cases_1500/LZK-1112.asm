; lzk1112.asm
        .MACRO A
        .MACRO B
        .MACRO C
        NOP
        .ENDM
        .ENDM
        .ENDM
START:  A
        B
        C
        .END START
