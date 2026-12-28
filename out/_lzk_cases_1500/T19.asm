; T19.asm
        .IFDEF FOO
        .WORD 1
        .ELSE
        .WORD 2
        .ENDC
        .IF 0
        .WORD 3
        .ENDC
        .END START