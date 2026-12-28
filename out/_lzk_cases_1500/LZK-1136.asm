; lzk1136.asm
        .MACRO M A
        .IF \A
        NOP
        .ENDC
        .ENDM
START:  M 1
        .END START
