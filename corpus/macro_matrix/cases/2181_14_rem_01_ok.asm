; Feature: .REM (14_rem) | case 1/20 | expected=OK
        .REM @
        unclosed-style comment 1
        @
START:  NOP
        .END START
