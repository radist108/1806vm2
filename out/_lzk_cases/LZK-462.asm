.MACRO M1
L1:     NOP
        .ENDM
        .MACRO M2
        BR L1
        .ENDM
START:  M1
        M2
        HALT
        .END START