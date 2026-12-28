; T40.asm
START:  MOV #1, R0
        MOV #1, @#001000
        MOV 4(R0), @4(R1)
        .END START