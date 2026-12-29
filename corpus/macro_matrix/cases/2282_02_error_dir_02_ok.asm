; Feature: .ERROR (02_error_dir) | case 2/20 | expected=OK
.IF 0
        .ERROR "suppressed 2"
.ENDC
START:  NOP
        .END START
