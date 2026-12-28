; m179.asm
        .MACRO M A
        .IF \A
        NOP
        .ENDC
        .ENDM
START:  M 1
        HALT
        .END START
