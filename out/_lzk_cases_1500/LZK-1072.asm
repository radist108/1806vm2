; lzk1072.asm
        .MACRO M
        .IRP X,<>
        NOP
        .ENDR
        .ENDM
START:  M
        .END START
