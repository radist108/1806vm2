; lzk1099.asm
        .MACRO M
        .IFDEF N
        .WORD 1
        .ENDC
        .ENDM
N       .EQU 1
START:  M
        .END START
