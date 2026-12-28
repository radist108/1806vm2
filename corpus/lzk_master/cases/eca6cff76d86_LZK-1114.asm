; lzk1114.asm
        .MACRO A
        B
        .ENDM
        .MACRO B
        A
        .ENDM
START:  A
        .END START
