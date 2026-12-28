; lzk1100.asm
        .MACRO M
        .IFNDEF N
        .WORD 1
        .ENDC
        .ENDM
START:  M
        .END START
