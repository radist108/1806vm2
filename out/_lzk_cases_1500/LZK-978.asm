; lzk978.asm
        .MACRO M
        NOP
        .MEXIT
        .ENDM
START:  M
        .END START
