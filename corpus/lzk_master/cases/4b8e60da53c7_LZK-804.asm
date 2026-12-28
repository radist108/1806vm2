; lzk804.asm
        .MACRO M X
        MOV #\X, R0
        MOV #\X, R1
        .ENDM
START:  M 5
        .END START
