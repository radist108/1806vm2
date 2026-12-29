; Feature: .ASECT (07_asect) | case 1/20 | expected=OK
        .ASECT
        . = 1002
START:  NOP
        .END START
