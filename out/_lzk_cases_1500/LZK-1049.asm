; lzk1049.asm
        .MACRO M
        .IFDEF N
        .WORD 1
        .ENDC
        .ENDM
START:  M
        .END START
