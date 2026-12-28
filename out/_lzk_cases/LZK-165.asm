START:  ASH R0, R2      ; 072RSS: R=0, SS=R2
        ASH R1, R3      ; 072RSS: R=1, SS=R3
        ASH R2, R4
        ASH R3, R5
        ASH R4, R6
        ASH R5, R7
        ASH R6, R0
        ASH R7, R1
        HALT
        .END START