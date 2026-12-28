; lzk1143.asm
        .MACRO M A
        ; \A
        NOP
        .ENDM
START:  M 5
        .END START
