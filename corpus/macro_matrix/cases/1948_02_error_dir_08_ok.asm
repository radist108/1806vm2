; Feature: .ERROR (02_error_dir) | case 8/20 | expected=OK
.IF 0
        .ERROR "suppressed 8"
.ENDC
START:  NOP
        .END START
