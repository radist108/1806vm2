; lzk1127.asm
        .MACRO M
        .WORD \?, \?
        .ENDM
START:  M
        .END START
