; Feature: .ERROR (02_error_dir) | case 1/20 | expected=OK
.IF 0
        .ERROR "suppressed 1"
.ENDC
START:  NOP
        .END START
