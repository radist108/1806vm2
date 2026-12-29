; Feature: .ASECT (07_asect) | case 4/20 | expected=OK
        .ASECT
        . = 1010
START:  NOP
        .END START
