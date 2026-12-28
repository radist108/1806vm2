; lzk1106.asm
        .MACRO M A
        .IF \A
        .WORD 1
        .ELSE
        .WORD 2
        .ENDC
        .ENDM
START:  M 0
        .END START
