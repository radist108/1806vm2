; lzk1009.asm
        .MACRO M
        NOP
        .ENDM
START:  .IFDEF M
        .WORD 1
        .ENDC
        M
        .END START
