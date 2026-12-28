; lzk1025.asm
        .MACRO M X
        L\X:
        .ENDM
START:  M 1
        BR L1
        .END START
