; lzk1107.asm
        .MACRO M A
        .IF \A
        .IF 1
        .WORD 1
        .ENDC
        .ENDC
        .ENDM
START:  M 1
        .END START
