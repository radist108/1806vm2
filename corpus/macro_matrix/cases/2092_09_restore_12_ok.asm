; Feature: .RESTORE (09_restore) | case 12/20 | expected=OK
START:  .SAVE
        MOV #1, R1
        .RESTORE
        MOV #14, R0
        .END START
