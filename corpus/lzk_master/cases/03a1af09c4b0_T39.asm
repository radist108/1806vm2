; T39.asm
START:  MOV @#001000, R0
        MOV #001000, R0
        MOV @(R0), R1
        MOV (R0), R1
        MOV 4(R0), R1
        MOV @4(R0), R1
        .END START