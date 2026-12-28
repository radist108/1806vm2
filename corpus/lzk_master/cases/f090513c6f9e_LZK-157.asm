START:  CLR R0
        CLR (R0)
        CLR (R0)+
        CLR @(R0)+
        CLR -(R0)
        CLR @-(R0)
        CLR 4(R0)
        CLR @4(R0)
        CLR #4
        CLR @#001000
        CLR L1
L1:     HALT
        .END START