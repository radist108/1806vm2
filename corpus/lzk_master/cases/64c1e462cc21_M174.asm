; m174.asm
        .MACRO M
1$:     NOP
        BR 1$
        .ENDM
START:  M
        HALT
        .END START
