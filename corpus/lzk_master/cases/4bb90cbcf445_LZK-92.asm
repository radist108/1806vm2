.MACRO M A, B
        MOV #\A, R0
        MOV #\B, R1
        .ENDM
START:  M 1, 2
        HALT
        .END START