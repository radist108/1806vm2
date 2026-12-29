; Feature: .ERROR (02_error_dir) | case 19/20 | expected=OK
.IF 0
        .ERROR "suppressed 19"
.ENDC
START:  NOP
        .END START
