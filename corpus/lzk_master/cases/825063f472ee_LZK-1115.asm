; lzk1115.asm
        .MACRO M A
        A
        .ENDM
        .MACRO N
        NOP
        .ENDM
START:  M N
        .END START
