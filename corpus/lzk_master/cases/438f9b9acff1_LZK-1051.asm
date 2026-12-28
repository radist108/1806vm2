; lzk1051.asm
        .MACRO M N
        .REPT \N
        NOP
        .ENDR
        .ENDM
START:  M 2
        .END START
