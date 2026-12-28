; T36.asm
START:  MOV R0, R1
        MOV (R0), R1
        MOV (R0)+, R1
        MOV @(R0)+, R1
        MOV -(R0), R1
        MOV @-(R0), R1
        MOV 4(R0), R1
        MOV @4(R0), R1
        MOV #4, R1
        MOV @#001000, R1
        MOV L1, R1
L1:     NOP
        .END START