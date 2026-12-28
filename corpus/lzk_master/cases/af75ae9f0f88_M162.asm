; m162.asm
        .MACRO M X
        MOV #\X, R0
        .ENDM
START:  M 5
        HALT
        .END START
