; lzk1108.asm
        .MACRO M N
        .REPT \N
        .IF 1
        NOP
        .ENDC
        .ENDR
        .ENDM
START:  M 2
        .END START
