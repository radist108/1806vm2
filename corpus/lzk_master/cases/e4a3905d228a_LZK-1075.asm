; lzk1075.asm
        .MACRO M
        .IF 1
1$:     NOP
        .ENDC
        .ENDM
START:  M
        .END START
