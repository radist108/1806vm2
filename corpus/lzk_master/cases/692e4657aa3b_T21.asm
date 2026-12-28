; T21.asm
        .MACRO LOAD X
        MOV #\X, R0
        .ENDM
START:  LOAD 5
        LOAD 10
        .END START