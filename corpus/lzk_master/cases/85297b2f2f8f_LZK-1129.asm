; lzk1129.asm
        .MACRO M A
        L\A:
        .ENDM
START:  M 1
        BR L1
        .END START
