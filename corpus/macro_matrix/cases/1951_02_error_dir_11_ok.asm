; Feature: .ERROR (02_error_dir) | case 11/20 | expected=OK
.IF 0
        .ERROR "suppressed 11"
.ENDC
START:  NOP
        .END START
