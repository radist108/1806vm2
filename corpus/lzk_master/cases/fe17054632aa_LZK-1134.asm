; lzk1134.asm
        .MACRO M A
        MOV \A, R0
        .ENDM
START:  M (R1)
        .END START
