; lzk1035.asm
        .MACRO M
        NOP
        .MEXIT
        HALT
        .ENDM
START:  M
        .END START
