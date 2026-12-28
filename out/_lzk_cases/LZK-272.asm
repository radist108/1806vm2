L1:     NOP
ADDR    .EQU L1
START:  .WORD ADDR
        HALT
        .END START