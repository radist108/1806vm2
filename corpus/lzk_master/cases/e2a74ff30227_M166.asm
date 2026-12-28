; m166.asm
        .MACRO M
        .WORD \N
        .ENDM
START:  M 5
        HALT
        .END START
