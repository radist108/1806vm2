; T37.asm
START:  MOV (SP)+, R0
        MOV R0, -(SP)
        MOV (PC)+, R0
        MOV R0, -(PC)
        .END START