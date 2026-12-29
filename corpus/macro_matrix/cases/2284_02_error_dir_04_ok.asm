; Feature: .ERROR (02_error_dir) | case 4/20 | expected=OK
.IF 0
        .ERROR "suppressed 4"
.ENDC
START:  NOP
        .END START
