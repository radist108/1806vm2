; lzk1038.asm
        .MACRO M
        NOP
        .ENDM
START:  M
        M
        .END START
