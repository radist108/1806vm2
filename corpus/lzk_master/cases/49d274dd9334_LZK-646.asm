; lzk646.asm
        .MACRO M
        NOP
        .MEXIT
        HALT
        .ENDM
START:  M
        .END START
