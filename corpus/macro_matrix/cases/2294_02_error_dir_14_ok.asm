; Feature: .ERROR (02_error_dir) | case 14/20 | expected=OK
.IF 0
        .ERROR "suppressed 14"
.ENDC
START:  NOP
        .END START
