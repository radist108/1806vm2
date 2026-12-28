; lzk1086.asm
        .MACRO M A
        .WORD \A
        .ENDM
L1:     NOP
START:  M L1-START
        .END START
