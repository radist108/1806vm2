.MACRO SPIN N
    MOV N, R0
10$:
    DEC R0
    BNE 10$
.ENDM
    SPIN R2
    SPIN R3
.END
