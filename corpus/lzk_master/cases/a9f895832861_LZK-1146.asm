; lzk1146.asm
        .MACRO M A
L1:     NOP
        BR \A
        .ENDM
START:  M L1
        .END START
