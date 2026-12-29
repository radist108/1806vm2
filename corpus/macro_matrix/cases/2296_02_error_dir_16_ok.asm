; Feature: .ERROR (02_error_dir) | case 16/20 | expected=OK
.IF 0
        .ERROR "suppressed 16"
.ENDC
START:  NOP
        .END START
