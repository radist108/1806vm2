; lzk633.asm
        .MACRO M
        NOP
        .ENDM
        .MACRO M
        HALT
        .ENDM
START:  M
        .END START
