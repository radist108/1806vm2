; lzk1023.asm
        .MACRO M A
        .WORD \A
        .ENDM
START:  M <<1+2>*3>
        .END START
