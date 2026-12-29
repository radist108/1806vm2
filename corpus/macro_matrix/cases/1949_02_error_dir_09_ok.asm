; Feature: .ERROR (02_error_dir) | case 9/20 | expected=OK
.IF 0
        .ERROR "suppressed 9"
.ENDC
START:  NOP
        .END START
