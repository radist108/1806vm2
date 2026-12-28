; m139.asm
        .MACRO NOP2
        NOP
        NOP
        .ENDM
START:  NOP2
        HALT
        .END START
