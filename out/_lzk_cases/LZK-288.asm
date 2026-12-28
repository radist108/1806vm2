.MACRO A
        NOP
        .ENDM
        .MACRO B
        A
        .ENDM
        .MACRO C
        B
        .ENDM
START:  C
        HALT
        .END START