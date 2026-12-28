; lzk1040.asm
        .MACRO M A,B,C,D,E,F,G,H,I,J
        .WORD \J
        .ENDM
START:  M 1,2,3,4,5,6,7,8,9,10
        .END START
