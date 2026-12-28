START:  MUL R0, R2      ; 070RSS: R=0, SS=R2
        MUL R2, R4      ; 070RSS: R=2, SS=R4
        MUL R4, R6      ; 070RSS: R=4, SS=R6
        MUL R6, R0      ; 070RSS: R=6, SS=R0
        HALT
        .END START