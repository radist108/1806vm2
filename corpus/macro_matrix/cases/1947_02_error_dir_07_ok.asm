; Feature: .ERROR (02_error_dir) | case 7/20 | expected=OK
.IF 0
        .ERROR "suppressed 7"
.ENDC
START:  NOP
        .END START
