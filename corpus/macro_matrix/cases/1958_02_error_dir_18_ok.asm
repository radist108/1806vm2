; Feature: .ERROR (02_error_dir) | case 18/20 | expected=OK
.IF 0
        .ERROR "suppressed 18"
.ENDC
START:  NOP
        .END START
