; T54.asm
        .MACRO M X
        NOP
        .ENDM
        .IF 1
START:  M 1
        .ENDC
        .END START