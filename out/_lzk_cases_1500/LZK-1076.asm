; lzk1076.asm
        .MACRO M
        .IF 0
1$:     NOP
        .ENDC
        BR 1$
        .ENDM
START:  M
        .END START
