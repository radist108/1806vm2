START:  MOV R0, R1
        MOV R0, (R1)
        MOV R0, (R1)+
        MOV R0, @(R1)+
        MOV R0, -(R1)
        MOV R0, @-(R1)
        MOV R0, 4(R1)
        MOV R0, @4(R1)
        MOV R0, #4
        MOV R0, @#001000
        MOV R0, L1
L1:     HALT
        .END START