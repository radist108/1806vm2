; T25.asm
        .MACRO M A
        .WORD .NARG
        .WORD .NCHR A
        .ENDM
START:  M ABC
        .END START