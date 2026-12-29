; Feature: .RESTORE (09_restore) | case 19/20 | expected=OK
START:  .SAVE
        MOV #1, R1
        .RESTORE
        MOV #23, R0
        .END START
