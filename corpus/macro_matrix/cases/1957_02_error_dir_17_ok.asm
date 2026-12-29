; Feature: .ERROR (02_error_dir) | case 17/20 | expected=OK
.IF 0
        .ERROR "suppressed 17"
.ENDC
START:  NOP
        .END START
