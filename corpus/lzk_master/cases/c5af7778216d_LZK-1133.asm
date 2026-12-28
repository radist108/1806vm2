; lzk1133.asm
        .MACRO M A
        MOV #\A, R0
        .ENDM
START:  M 5
        .END START
