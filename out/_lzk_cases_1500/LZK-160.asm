START:  MOVB R0, R1
        MOVB R0, (R1)
        MOVB R0, (R1)+
        MOVB R0, @(R1)+
        MOVB R0, -(R1)
        MOVB R0, @-(R1)
        MOVB R0, 4(R1)
        MOVB R0, @4(R1)
        MOVB R0, #4
        MOVB R0, @#001000
        MOVB R0, L1
L1:     HALT
        .END START