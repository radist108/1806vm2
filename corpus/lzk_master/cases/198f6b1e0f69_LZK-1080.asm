; lzk1080.asm
        .MACRO M
        NOP
        .MEXIT
        NOP
        .MEXIT
        NOP
        .ENDM
START:  M
        .END START
