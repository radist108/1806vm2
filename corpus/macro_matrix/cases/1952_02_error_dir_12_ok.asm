; Feature: .ERROR (02_error_dir) | case 12/20 | expected=OK
.IF 0
        .ERROR "suppressed 12"
.ENDC
START:  NOP
        .END START
