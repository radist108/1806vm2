; lzk1061.asm
        .MACRO M A
        .WORD \A
        .ENDM
START:  M <1,2>
        .END START
