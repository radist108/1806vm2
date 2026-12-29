; Feature: .ERROR (02_error_dir) | case 6/20 | expected=OK
.IF 0
        .ERROR "suppressed 6"
.ENDC
START:  NOP
        .END START
