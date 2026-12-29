; Feature: .ERROR (02_error_dir) | case 13/20 | expected=OK
.IF 0
        .ERROR "suppressed 13"
.ENDC
START:  NOP
        .END START
