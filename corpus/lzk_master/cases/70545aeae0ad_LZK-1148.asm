; lzk1148.asm
        .MACRO M A
        MOV \A, R0
        .ENDM
START:  M (R1)+
        .END START
