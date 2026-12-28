START:  CLRB R0
        CLRB (R0)
        CLRB (R0)+
        CLRB @(R0)+
        CLRB -(R0)
        CLRB @-(R0)
        CLRB 4(R0)
        CLRB @4(R0)
        CLRB #4
        CLRB @#001000
        CLRB L1
L1:     HALT
        .END START