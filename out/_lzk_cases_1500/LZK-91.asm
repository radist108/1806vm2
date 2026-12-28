.MACRO LOAD X
        MOV #\X, R0
        .ENDM
START:  LOAD 5
        HALT
        .END START