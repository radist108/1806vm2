; T31.asm
START:  JMP L1
        JSR R5, SUB1
        RTS R5
SUB1:   NOP
        RTS R5
L1:     MARK 0
        SOB R4, START
        .END START